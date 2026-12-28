"""AES-256-GCM em Python puro, compatível com o ``AES/GCM/NoPadding`` do app sXtream.

O Python do Kodi não traz AES e Fire Stick/TV Box não instalam pacotes. Só a cifragem
de bloco é necessária: o modo GCM usa a mesma operação para cifrar e decifrar.
"""

from __future__ import annotations

import hmac
import os
import struct

IV_BYTES = 12
TAG_BYTES = 16
_REDUCTION = 0xE1 << 120


def _build_tables() -> tuple[list[int], list[list[int]]]:
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = exp[i + 255] = x
        log[x] = i
        x ^= (x << 1) ^ (0x11B if x & 0x80 else 0)
    sbox = []
    for value in range(256):
        inv = exp[255 - log[value]] if value else 0
        s = inv ^ 0x63
        for shift in range(1, 5):
            s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
        sbox.append(s)
    rounds: list[list[int]] = [[], [], [], []]
    for s in sbox:
        s2 = (s << 1) ^ (0x11B if s & 0x80 else 0)
        word = (s2 << 24) | (s << 16) | (s << 8) | (s2 ^ s)
        for table in rounds:
            table.append(word)
            word = (word >> 8) | ((word & 0xFF) << 24)
    return sbox, rounds


_SBOX, (_T0, _T1, _T2, _T3) = _build_tables()


def _sub_word(word: int) -> int:
    return (
        (_SBOX[word >> 24] << 24)
        | (_SBOX[(word >> 16) & 0xFF] << 16)
        | (_SBOX[(word >> 8) & 0xFF] << 8)
        | _SBOX[word & 0xFF]
    )


class AesGcm:
    """Cifra autenticada com chave de 256 bits; a saída é ``iv + texto cifrado + tag``."""

    def __init__(self, key: bytes) -> None:
        if len(key) != 32:
            raise ValueError("A chave AES-256 deve ter 32 bytes")
        self._round_keys = self._expand_key(key)
        self._ghash_tables = self._build_ghash_tables(
            int.from_bytes(self._encrypt_block(0, 0, 0, 0), "big")
        )

    @staticmethod
    def _expand_key(key: bytes) -> list[int]:
        words = list(struct.unpack(">8I", key))
        rcon = 1
        for i in range(8, 60):
            word = words[i - 1]
            if i % 8 == 0:
                word = _sub_word(((word << 8) | (word >> 24)) & 0xFFFFFFFF) ^ (rcon << 24)
                rcon <<= 1
            elif i % 8 == 4:
                word = _sub_word(word)
            words.append(words[i - 8] ^ word)
        return words

    def _encrypt_block(self, a: int, b: int, c: int, d: int) -> bytes:
        k = self._round_keys
        t0, t1, t2, t3 = _T0, _T1, _T2, _T3
        a ^= k[0]
        b ^= k[1]
        c ^= k[2]
        d ^= k[3]
        for i in range(4, 56, 4):
            a, b, c, d = (
                t0[a >> 24] ^ t1[(b >> 16) & 255] ^ t2[(c >> 8) & 255] ^ t3[d & 255] ^ k[i],
                t0[b >> 24] ^ t1[(c >> 16) & 255] ^ t2[(d >> 8) & 255] ^ t3[a & 255] ^ k[i + 1],
                t0[c >> 24] ^ t1[(d >> 16) & 255] ^ t2[(a >> 8) & 255] ^ t3[b & 255] ^ k[i + 2],
                t0[d >> 24] ^ t1[(a >> 16) & 255] ^ t2[(b >> 8) & 255] ^ t3[c & 255] ^ k[i + 3],
            )
        # Última rodada: só a S-box, sem MixColumns.
        s = _SBOX
        return struct.pack(
            ">4I",
            *(
                (s[w >> 24] << 24 | s[x >> 16 & 255] << 16 | s[y >> 8 & 255] << 8 | s[z & 255])
                ^ round_key
                for w, x, y, z, round_key in (
                    (a, b, c, d, k[56]),
                    (b, c, d, a, k[57]),
                    (c, d, a, b, k[58]),
                    (d, a, b, c, k[59]),
                )
            ),
        )

    @staticmethod
    def _build_ghash_tables(h: int) -> list[list[int]]:
        """Uma tabela por byte do bloco: a multiplicação por H vira 16 consultas."""
        tables = []
        power = h
        for _ in range(16):
            table = [0] * 256
            bit = 0x80
            while bit:
                table[bit] = power
                power = (power >> 1) ^ (_REDUCTION if power & 1 else 0)
                bit >>= 1
            for value in range(1, 256):
                low = value & -value
                table[value] = table[low] ^ table[value ^ low]
            tables.append(table)
        return tables

    def _tag(self, iv: bytes, ciphertext: bytes, aad: bytes) -> bytes:
        tables = self._ghash_tables
        y = 0
        for data in (aad, ciphertext):
            for start in range(0, len(data), 16):
                y ^= int.from_bytes(data[start : start + 16].ljust(16, b"\0"), "big")
                y = self._multiply(tables, y)
        y ^= (len(aad) * 8 << 64) | (len(ciphertext) * 8)
        y = self._multiply(tables, y)
        mask = self._encrypt_block(*struct.unpack(">3I", iv), 1)
        return (y ^ int.from_bytes(mask, "big")).to_bytes(16, "big")

    @staticmethod
    def _multiply(tables: list[list[int]], y: int) -> int:
        out = 0
        for table, byte in zip(tables, y.to_bytes(16, "big")):
            out ^= table[byte]
        return out

    def _ctr(self, iv: bytes, data: bytes) -> bytes:
        if not data:
            return b""
        a, b, c = struct.unpack(">3I", iv)
        block = self._encrypt_block
        size = len(data)
        stream = b"".join(block(a, b, c, n) for n in range(2, 2 + (size + 15) // 16))[:size]
        return (int.from_bytes(data, "big") ^ int.from_bytes(stream, "big")).to_bytes(size, "big")

    def encrypt(self, plaintext: bytes, aad: bytes, iv: bytes | None = None) -> bytes:
        """O ``iv`` só é informado em teste: repeti-lo com a mesma chave quebra a cifra."""
        iv = iv or os.urandom(IV_BYTES)
        ciphertext = self._ctr(iv, plaintext)
        return iv + ciphertext + self._tag(iv, ciphertext, aad)

    def decrypt(self, payload: bytes, aad: bytes) -> bytes | None:
        """Devolve ``None`` se a chave, o AAD ou o conteúdo não conferirem."""
        if len(payload) < IV_BYTES + TAG_BYTES:
            return None
        iv = payload[:IV_BYTES]
        ciphertext = payload[IV_BYTES:-TAG_BYTES]
        if not hmac.compare_digest(self._tag(iv, ciphertext, aad), payload[-TAG_BYTES:]):
            return None
        return self._ctr(iv, ciphertext)
