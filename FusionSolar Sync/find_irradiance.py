from __future__ import annotations

import json
import time
from collections import defaultdict
from typing import Any

import requests

from config import HOST
from fusion_login import create_session


STATION_CODE = "NE=51519392"
DEVICE_CACHE_FILE = "device_cache.json"
WAIT_SECONDS = 60


SEARCH_WORDS = (
    "irradi",
    "radiat",
    "poa",
    "solar",
    "sun",
)


def get_headers(session: requests.Session) -> dict[str, str]:
    return {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json",
        "XSRF-TOKEN": session.cookies.get("XSRF-TOKEN", ""),
    }


def load_devices() -> list[dict[str, Any]]:
    with open(DEVICE_CACHE_FILE, "r", encoding="utf-8") as file:
        cache = json.load(file)

    devices = cache.get(STATION_CODE, [])

    if not isinstance(devices, list):
        return []

    return devices


def get_device_kpi(
    session: requests.Session,
    device_ids: list[int],
    device_type: int,
) -> list[dict[str, Any]]:

    response = session.post(
        HOST + "/thirdData/getDevRealKpi",
        headers=get_headers(session),
        json={
            "devIds": ",".join(str(device_id) for device_id in device_ids),
            "devTypeId": device_type,
        },
        timeout=30,
    )

    result = response.json()

    print("\nAPI RESULT:")
    print(result)

    if not result.get("success"):
        return []

    data = result.get("data", [])
    return data if isinstance(data, list) else []


def contains_irradiance_key(key: str) -> bool:
    key_lower = key.lower()

    return any(
        search_word in key_lower
        for search_word in SEARCH_WORDS
    )


def main() -> None:
    session = create_session()

    if session is None:
        raise SystemExit("LOGIN FAILED")

    devices = load_devices()

    print("TOTAL DEVICES:", len(devices))

    grouped_devices: dict[int, list[dict[str, Any]]] = defaultdict(list)

    for device in devices:
        device_type = device.get("devTypeId")

        if device_type is None:
            continue

        grouped_devices[int(device_type)].append(device)

    found_items: list[dict[str, Any]] = []

    for device_type, device_list in grouped_devices.items():

        # ข้าม Inverter เพื่อลดจำนวน API Call
        if device_type == 1:
            continue

        device_ids = [
            int(device["id"])
            for device in device_list
            if device.get("id") is not None
        ]

        print("\n======================================")
        print("DEVICE TYPE:", device_type)
        print("DEVICE COUNT:", len(device_ids))

        for device in device_list:
            print(
                "DEVICE:",
                device.get("id"),
                device.get("devName"),
            )

        if not device_ids:
            continue

        rows = get_device_kpi(
            session=session,
            device_ids=device_ids,
            device_type=device_type,
        )

        for row in rows:
            device_id = row.get("devId") or row.get("id")
            item_map = row.get("dataItemMap", {}) or {}

            print("\nDEVICE KPI ID:", device_id)

            for key, value in item_map.items():
                print(f"{key}: {value}")

                if contains_irradiance_key(key):
                    found_items.append({
                        "device_type": device_type,
                        "device_id": device_id,
                        "key": key,
                        "value": value,
                    })

        print(f"\nรอ {WAIT_SECONDS} วินาที ก่อนเรียก Device Type ต่อไป")
        time.sleep(WAIT_SECONDS)

    print("\n======================================")
    print("IRRADIANCE SEARCH RESULT")
    print("======================================")

    if not found_items:
        print("ไม่พบค่า Irradiance จากอุปกรณ์ทุกประเภท")
        print("อาจไม่ได้เปิดเผยค่านี้ผ่าน Northbound API")
    else:
        for item in found_items:
            print(item)


if __name__ == "__main__":
    main()