import pandas as pd
import math
import gspread
import datetime
import json
import os
import time 

PREFIX_CANT_USE = [
    "bar_",
    "job_",
    "coin_",
    "card_",
    "rd_",
    "ticket_"
]

DATE = datetime.datetime.now().strftime("%d-%m-%Y %H-%M")

output_lua_file = 'items-test.lua'
cache, loadCache, cache_file = None, False, './cache/cache.json'

new_cache = {}
change_logs = []
access = gspread.service_account(filename='./file.json')
sheet = access.open_by_key('SHEET_ID_HERE')
ws = sheet.get_worksheet_by_id('WORKSHEET_ID_HERE')
data = ws.get_all_records(
    head=2,
    expected_headers=['ชื่อเสก', 'ชื่อในเกม', 'หมวดหมู่'],
)

df = pd.DataFrame(data)

def canUse(name):
    """ตรวจสอบว่าไอเทมสามารถใช้ได้หรือไม่"""
    # Remove quotes from name for proper checking
    clean_name = name.strip('"')
    can_use = not any(clean_name.startswith(prefix) for prefix in PREFIX_CANT_USE)
    return can_use

retry_delay = 5
try:
    with open(cache_file, 'r', encoding='utf-8') as f:
        cache = f.read()
        cache = json.loads(cache)
        loadCache = True
        print("Cache loaded successfully.")
        f.close()
        os.rename(cache_file, cache_file.replace('.json', f'_{datetime.datetime.now().strftime("%d-%m-%Y %H-%M")}.json'))
        print(f"เปลี่ยนชื่อไฟล์แคชเป็น {cache_file.replace('.json', f'_{datetime.datetime.now().strftime('%d-%m-%Y %H-%M')}.json')}")
except FileNotFoundError:
    print("Cache file not found.")
except Exception as e:
    print(f"An error occurred: {e}")
except PermissionError as e:
    print(f"ไฟล์กำลังถูกใช้งาน, ลองใหม่ใน {retry_delay} วินาที...")
    time.sleep(retry_delay)

try:
    # อ่านไฟล์ CSV ด้วย pandas
    # เริ่มสร้างสตริงสำหรับไฟล์ Lua
    lua_string = f"SettingItems = {{ --Pacth Update At: {DATE}\n"

    # วนลูปในแต่ละแถวของข้อมูล
    for index, row in df.iterrows():
        # --- การดึงและจัดระเบียบข้อมูล ---
        
        # ทำความสะอาดชื่อคอลัมน์และดึงชื่อไอเทม
        row.index = row.index.str.strip()
        name = f'"{row.get("ชื่อเสก", "unknown_item").strip()}"'
        if name != '""':
            # แปลงค่า 'rare' ให้เป็นตัวเลข
            rare_val = row.get("Rank", "0")
            rare = 0  # ค่าเริ่มต้น
            if isinstance(rare_val, str):
                parts = rare_val.split('-')
                if len(parts) > 1:
                    try:
                        rare = int(parts[-1].strip())
                    except (ValueError, TypeError):
                        rare = 0
            elif isinstance(rare_val, (int, float)) and not math.isnan(rare_val):
                rare = int(rare_val)

            # ฟังก์ชันแปลงค่า boolean เป็นสตริง "true" หรือ "false"
            def to_lua_bool(value):
                if isinstance(value, bool):
                    return str(value).lower()
                if isinstance(value, str):
                    return "true" if value.strip().lower() == 'true' else "false"
                return "false"

            # แปลงค่าทั้งหมด
            search = to_lua_bool(row.get("ตร.ดึง"))
            give = to_lua_bool(row.get("กิฟได้"))
            drop = to_lua_bool(row.get("ทิ้ง"))
            trunk = to_lua_bool(row.get("เข้าท้ายรถ"))
            vault = to_lua_bool(row.get("เข้าตู้ส่วนตัว"))
            society_vault = to_lua_bool(row.get("ตู้หน่วยงาน"))
            gang_vault = to_lua_bool(row.get("เข้าตู้กลุ่ม"))
            only_gang = to_lua_bool(row.get("ส่งได้เฉพาะแก๊ง"))
            item_type = row.get("หมวดหมู่", "unknown").strip()

            temp_use = canUse(name)
            use = not temp_use and temp_use or to_lua_bool(row.get("กดใช้ได้", "false"))

            # --- การสร้างสตริงตาม Format ---
            lua_string += f"    [{name}] = {{"
            lua_string += f"rare = {rare}, "
            lua_string += f"item_type = '{item_type}', "
            lua_string += f"give = {give}, "
            lua_string += f"drop = {drop}, "
            lua_string += f"search = {search}, "
            lua_string += f"use = { str.lower( str(use) ) }, "
            lua_string += f"trunk = {trunk}, "
            lua_string += f"vault = {{ personal = {vault}, society_vault = {society_vault}, gang_vault = {gang_vault}}}, "
            lua_string += f"only_gang = {only_gang}"
            lua_string += "},\n"

            new_cache[name] = {
                "rare": rare,
                "item_type": item_type,
                "give": give,
                "drop": drop,
                "search": search,
                "use": use,
                "trunk": trunk,
                "vault": {
                    "personal": vault,
                    "society_vault": society_vault,
                    "gang_vault": gang_vault
                },
                "only_gang": only_gang
            }

            if loadCache and name not in cache and name in new_cache:
                change_logs.append(f"Item '{name}' is new: {new_cache[name]}")
            elif loadCache and name in cache:
                if cache[name] != new_cache[name]:
                    if cache[name].get("rare") != new_cache[name].get("rare"):
                        change_logs.append(f"Item '{name}' rarity has changed: {cache[name]['rare']} -> {new_cache[name]['rare']}")
                    elif cache[name].get("item_type") != new_cache[name].get("item_type"):
                        change_logs.append(f"Item '{name}' type has changed: {cache[name]['item_type']} -> {new_cache[name]['item_type']}")
                    elif cache[name].get("give") != new_cache[name].get("give"):
                        change_logs.append(f"Item '{name}' give has changed: {cache[name]['give']} -> {new_cache[name]['give']}")
                    elif cache[name].get("drop") != new_cache[name].get("drop"):
                        change_logs.append(f"Item '{name}' drop has changed: {cache[name]['drop']} -> {new_cache[name]['drop']}")
                    elif cache[name].get("search") != new_cache[name].get("search"):
                        change_logs.append(f"Item '{name}' search has changed: {cache[name]['search']} -> {new_cache[name]['search']}")
                    elif cache[name].get("use") != new_cache[name].get("use"):
                        change_logs.append(f"Item '{name}' use has changed: {cache[name]['use']} -> {new_cache[name]['use']}")
                    elif cache[name].get("trunk") != new_cache[name].get("trunk"):
                        change_logs.append(f"Item '{name}' trunk has changed: {cache[name]['trunk']} -> {new_cache[name]['trunk']}")
                    elif cache[name].get("vault") != new_cache[name].get("vault"):
                        change_logs.append(f"Item '{name}' vault has changed: {cache[name]['vault']} -> {new_cache[name]['vault']}")
                    elif cache[name].get("only_gang") != new_cache[name].get("only_gang"):
                        change_logs.append(f"Item '{name}' only_gang has changed: {cache[name]['only_gang']} -> {new_cache[name]['only_gang']}")

            

    # ปิดตาราง Lua
    lua_string += "}\n"

    # เปลี่ยนชื่อไฟล แล้วก็สร้างไฟล์ใหม่
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(new_cache, f, ensure_ascii=False, indent=4)

    with open(f'./logs/log_{datetime.datetime.now().strftime("%d-%m-%Y %H-%M")}.txt', 'w', encoding='utf-8') as f:
        f.write("\n".join(change_logs))

    # --- บันทึกสตริงลงในไฟล์ .lua ---
    with open(output_lua_file, 'w', encoding='utf-8') as f:
        f.write(lua_string)

    print(f"ไฟล์ '{output_lua_file}' ถูกสร้างและบันทึกเรียบร้อยแล้วครับ")

except Exception as e:
    print(f"เกิดข้อผิดพลาด: {e}")

