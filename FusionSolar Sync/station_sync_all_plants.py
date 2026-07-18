from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

import requests

from config import HOST, PLANTS
from fusion_login import create_session

GOOGLE_URL = "https://script.google.com/macros/s/AKfycby5OeE8sv46BTbuhfhXDmFkCX4Bk6kr1rQZC9krptf8giHp58OO-LZNaEKzkW4aC7r0/exec"

SYNC_INTERVAL_SECONDS = 600       # ทุก 10 นาที
REQUEST_TIMEOUT = 30
RATE_LIMIT_WAIT_SECONDS = 60
MAX_RETRIES = 5
WAIT_BETWEEN_API_CALLS = 60       # ลดโอกาส failCode 407
DEVICE_CACHE_FILE = Path("device_cache.json")
DEVICE_CACHE_MAX_AGE = 24 * 60 * 60

# เริ่มจาก Zone 2 / IDM-NPT ก่อน
TARGET_STATION_CODE = "NE=51519392"

# ชื่อ key Irradiance ที่พบบ่อยใน EMI รุ่นต่าง ๆ
IRRADIANCE_KEYS = (
    "irradiation_intensity",
    "radiation_intensity",
    "irradiance",
    "total_irradiance",
    "horizontal_irradiance",
    "poa_irradiance",
)


def to_number(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def create_fusion_session() -> requests.Session:
    session = create_session()
    if session is None:
        raise RuntimeError("FusionSolar login failed")
    return session


def headers(session: requests.Session) -> dict[str, str]:
    return {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json",
        "XSRF-TOKEN": session.cookies.get("XSRF-TOKEN", ""),
    }


def post_fusion(
    session: requests.Session,
    endpoint: str,
    payload: dict[str, Any],
    label: str,
) -> dict[str, Any] | None:
    url = HOST + endpoint

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.post(
                url,
                headers=headers(session),
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            result = response.json()

            print(f"\n{label} REQUEST")
            print(payload)
            print(f"{label} RESULT")
            print(result)

            if result.get("success"):
                return result

            if result.get("failCode") == 407:
                print(
                    f"API LIMIT: รอ {RATE_LIMIT_WAIT_SECONDS} วินาที "
                    f"ก่อนลองใหม่ ({attempt}/{MAX_RETRIES})"
                )
                time.sleep(RATE_LIMIT_WAIT_SECONDS)
                continue

            if result.get("failCode") == 305:
                print("SESSION EXPIRED")
                return None

            return result

        except (requests.RequestException, ValueError) as error:
            print(f"{label} ERROR: {error}")
            if attempt < MAX_RETRIES:
                time.sleep(RATE_LIMIT_WAIT_SECONDS)

    return None


def find_target_plant() -> dict[str, Any]:
    for plant in PLANTS:
        if plant.get("stationCode") == TARGET_STATION_CODE:
            return plant
    raise RuntimeError(f"ไม่พบ {TARGET_STATION_CODE} ใน PLANTS")


def cache_is_valid() -> bool:
    if not DEVICE_CACHE_FILE.exists():
        return False
    age = time.time() - DEVICE_CACHE_FILE.stat().st_mtime
    return age < DEVICE_CACHE_MAX_AGE


def get_device_list(
    session: requests.Session,
    station_code: str,
) -> list[dict[str, Any]]:
    if cache_is_valid():
        try:
            cached = json.loads(DEVICE_CACHE_FILE.read_text(encoding="utf-8"))
            devices = cached.get(station_code, [])
            if devices:
                print(f"ใช้ Device cache: {len(devices)} อุปกรณ์")
                return devices
        except (OSError, ValueError):
            pass

    result = post_fusion(
        session,
        "/thirdData/getDevList",
        {"stationCodes": station_code},
        "DEVICE LIST",
    )
    devices = result.get("data", []) if result and result.get("success") else []

    if devices:
        cache_data: dict[str, Any] = {}
        if DEVICE_CACHE_FILE.exists():
            try:
                cache_data = json.loads(
                    DEVICE_CACHE_FILE.read_text(encoding="utf-8")
                )
            except (OSError, ValueError):
                cache_data = {}
        cache_data[station_code] = devices
        DEVICE_CACHE_FILE.write_text(
            json.dumps(cache_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return devices


def get_station_kpi(
    session: requests.Session,
    station_code: str,
) -> dict[str, Any]:
    result = post_fusion(
        session,
        "/thirdData/getStationRealKpi",
        {"stationCodes": station_code},
        "STATION KPI",
    )
    if not result or not result.get("success") or not result.get("data"):
        return {}
    return result["data"][0].get("dataItemMap", {}) or {}


def get_device_kpis(
    session: requests.Session,
    dev_ids: list[int],
    dev_type_id: int,
    label: str,
) -> list[dict[str, Any]]:
    if not dev_ids:
        return []

    # Huawei รองรับหลาย id ใน string คั่นด้วย comma
    result = post_fusion(
        session,
        "/thirdData/getDevRealKpi",
        {
            "devIds": ",".join(str(dev_id) for dev_id in dev_ids),
            "devTypeId": dev_type_id,
        },
        label,
    )
    if not result or not result.get("success"):
        return []
    data = result.get("data", [])
    return data if isinstance(data, list) else []


def sum_plant_actual_power(device_rows: list[dict[str, Any]]) -> float:
    total = 0.0
    online_count = 0

    for row in device_rows:
        item_map = row.get("dataItemMap", {}) or {}
        power = to_number(item_map.get("active_power"))
        total += power
        if power > 0:
            online_count += 1

    print(f"INVERTERS RETURNED : {len(device_rows)}")
    print(f"INVERTERS PRODUCING: {online_count}")
    print(f"TOTAL ACTUAL POWER : {total:.3f} kW")
    return round(total, 3)


def extract_irradiance(emi_rows: list[dict[str, Any]]) -> float:
    if not emi_rows:
        print("ไม่พบ EMI KPI")
        return 0.0

    item_map = emi_rows[0].get("dataItemMap", {}) or {}
    print("\n================ EMI KPI ================")
    for key, value in item_map.items():
        print(f"{key} : {value}")
    print("=========================================\n")

    for key in IRRADIANCE_KEYS:
        if key in item_map and item_map[key] is not None:
            value = to_number(item_map[key])
            print(f"IRRADIANCE KEY : {key}")
            print(f"IRRADIANCE     : {value} W/m²")
            return value

    # fallback: หาคีย์ที่มี radiation/irradiance
    for key, raw_value in item_map.items():
        key_lower = key.lower()
        if "irradi" in key_lower or "radiat" in key_lower:
            value = to_number(raw_value)
            print(f"IRRADIANCE KEY (AUTO): {key}")
            print(f"IRRADIANCE           : {value} W/m²")
            return value

    print("ยังไม่พบคีย์ Irradiance ใน EMI KPI")
    return 0.0


def send_google(payload: dict[str, Any]) -> bool:
    try:
        response = requests.post(
            GOOGLE_URL,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        print("\nGOOGLE RESPONSE")
        print(response.text)
        result = response.json()
        return bool(result.get("success"))
    except (requests.RequestException, ValueError) as error:
        print("GOOGLE ERROR:", error)
        return False


def sync_once(session: requests.Session, plant: dict[str, Any]) -> None:
    station_code = str(plant["stationCode"])
    plant_name = str(plant["name"])
    now = dt.datetime.now()

    print("\n================================================")
    print("SYNC TIME   :", now.strftime("%Y-%m-%d %H:%M:%S"))
    print("PLANT       :", plant_name)
    print("STATION CODE:", station_code)
    print("================================================")

    devices = get_device_list(session, station_code)
    inverter_ids = [
        int(device["id"])
        for device in devices
        if device.get("devTypeId") == 1
        and not str(device.get("devName", "")).lower().startswith("old")
    ]
    emi_ids = [
        int(device["id"])
        for device in devices
        if device.get("devTypeId") == 10
    ]

    print(f"ACTIVE INVERTER IDS: {len(inverter_ids)}")
    print(f"EMI IDS            : {emi_ids}")

    station_kpi = get_station_kpi(session, station_code)
    if not station_kpi:
        raise RuntimeError("ไม่พบ Station KPI")

    time.sleep(WAIT_BETWEEN_API_CALLS)
    inverter_rows = get_device_kpis(
        session,
        inverter_ids,
        1,
        "ALL INVERTER KPI",
    )
    actual_power = sum_plant_actual_power(inverter_rows)

    time.sleep(WAIT_BETWEEN_API_CALLS)
    emi_rows = get_device_kpis(
        session,
        emi_ids,
        10,
        "EMI KPI",
    )
    irradiance = extract_irradiance(emi_rows)

    energy_yield = to_number(station_kpi.get("day_power"))

    payload = {
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "plant_code": station_code,
        "plant_name": plant_name,
        "actual": actual_power,
        "irradiance": irradiance,
        "energy_yield": energy_yield,
    }

    print("\nDATA TO GOOGLE SHEET")
    print(payload)
    send_google(payload)


def main() -> None:
    session = create_fusion_session()
    plants = [plant for plant in PLANTS if plant.get("stationCode")]

    print("==============================")
    print("FUSIONSOLAR LOGIN SUCCESS")
    print(f"SYNC PLANTS: {len(plants)}")
    print("SYNC CYCLE TARGET: EVERY 10 MINUTES")
    print("==============================")

    while True:
        cycle_started = time.time()

        for index, plant in enumerate(plants, start=1):
            try:
                print(f"\nPLANT {index}/{len(plants)}")
                sync_once(session, plant)
            except Exception as error:
                print("SYNC ERROR:", plant.get("name"), error)

            if index < len(plants):
                time.sleep(WAIT_BETWEEN_API_CALLS)

        elapsed = time.time() - cycle_started
        wait_seconds = max(0, SYNC_INTERVAL_SECONDS - elapsed)
        print(f"\nรอ {wait_seconds:.0f} วินาที ก่อน Sync รอบถัดไป")
        time.sleep(wait_seconds)


if __name__ == "__main__":
    main()