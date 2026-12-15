"""Protect locally saved credentials for the signed-in Windows account."""

import os
import base64
import ctypes as ct
from fastapi import HTTPException

PREFIX = "dpapi:"


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("ptr", ct.c_void_p)]


def transform(data, encode):
    buf = ct.create_string_buffer(data)
    src = Blob(len(data), ct.cast(buf, ct.c_void_p))
    dest = Blob()
    fn = (
        ct.windll.crypt32.CryptProtectData
        if encode
        else ct.windll.crypt32.CryptUnprotectData
    )
    if not fn(ct.byref(src), None, None, None, None, 1, ct.byref(dest)):
        raise HTTPException(
            409, "Windows 无法处理密钥，请使用原 Windows 账户或重新配置密钥。"
        )
    try:
        return ct.string_at(dest.ptr, dest.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.ptr))


def seal(value):
    if not value or os.name != "nt":
        return value
    return PREFIX + base64.b64encode(transform(value.encode(), True)).decode()


def unseal(value):
    if not value.startswith(PREFIX):
        return value
    if os.name != "nt":
        raise HTTPException(409, "此密钥由 Windows 保护，请重新设置。")
    return transform(base64.b64decode(value[len(PREFIX) :]), False).decode()
