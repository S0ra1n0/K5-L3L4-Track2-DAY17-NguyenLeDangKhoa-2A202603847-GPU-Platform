"""Section 2 · stage 5b · how parcels are split across worker processes.  YOU EDIT THIS FILE.

Each worker process receives the FULL list of parcel ids and keeps only the ones where
shard_of(shard_key(parcel), n) == its rank. Run `python run.py s2 shard` and read the report:
every parcel must be processed exactly once, and no worker should carry most of the load.
There are two separate problems in the code below.
"""
from __future__ import annotations

import zlib


def shard_key(parcel_id: str) -> str:
    # parcel ids look like "HCM-0042-0000137": depot - route - sequence.
    # Fix 2 (skew): the depot alone has 9/20 of parcels in HCM, so one worker carries ~half the load.
    # The full id is unique per parcel, so keys spread evenly.
    return parcel_id


def shard_of(key: str, n: int) -> int:
    # Fix 1 (correctness): built-in hash() of str is salted per process (PYTHONHASHSEED), so two
    # spawned workers disagree -> parcels lost or duplicated. crc32 is the same in every process.
    return zlib.crc32(key.encode()) % n
