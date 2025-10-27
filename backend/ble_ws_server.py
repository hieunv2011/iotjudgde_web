import asyncio
import json
import websockets
from bleak import BleakScanner, BleakClient, BleakError
import logging

# Cấu hình logging
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s [%(levelname)s] %(message)s")

connected_clients = set()

# BLE UUIDs
SERVICE_UUID = "fe313e1e-dcfc-4d0c-b7ab-533d67298230"
DEV_ID_UUID = "e3301946-d925-4ee7-be81-5b1dd15e753f"
CONFIG_UUID = "57fb1ee5-e84a-4fb0-a6b4-f734bbce6978"

# ---------------------- Scan Devices ----------------------
async def scan_devices():
    logging.debug("Starting BLE scan...")
    devices = {}

    def detection_callback(device, advertisement_data):
        logging.debug(f"Detected device: {device.name} ({device.address})")
        if device.name and device.name.startswith("iDriveJudge"):
            # Chỉ lưu name và address, không lấy device_id từ manufacturer data hay address
            devices[device.address] = {
                "name": device.name,
                "address": device.address
            }

    scanner = BleakScanner(detection_callback)
    try:
        await scanner.start()
        logging.debug("Scanner started")
        await asyncio.sleep(3.0)
        await scanner.stop()
        logging.debug("Scanner stopped")
    except Exception as e:
        logging.error(f"Error during BLE scan: {e}")

    result = list(devices.values())
    logging.debug(f"Scan result: {result}")
    return result

# ---------------------- Read Device Detail ----------------------
# async def read_device_detail(address: str):
#     try:
#         async with BleakClient(address) as client:
#             logging.debug(f"Connected to {address}")

#             # Request MTU 512 (Bleak may not support on all platforms)
#             try:
#                 mtu = await client.request_mtu(512)
#                 logging.debug(f"MTU set to {mtu}")
#             except Exception as e:
#                 logging.warning(f"Failed to request MTU: {e}")

#             # Discover services
#             services = await client.get_services()
#             if SERVICE_UUID not in [s.uuid for s in services]:
#                 logging.warning(f"Service {SERVICE_UUID} not found on device {address}")
#                 return None

#             # Read Device ID characteristic
#             dev_id_bytes = await client.read_gatt_char(DEV_ID_UUID)
#             dev_id = dev_id_bytes.decode("utf-8")
#             logging.debug(f"Read DEV ID: {dev_id}")
#             return dev_id

#     except BleakError as e:
#         logging.error(f"BLE error reading DEV ID from {address}: {e}")
#         return None
#     except Exception as e:
#         logging.error(f"Failed to read DEV ID from {address}: {e}")
#         return None

#     try:
#         async with BleakClient(address) as client:
#             logging.debug(f"Step 1: Connected to {address} for writing config")

#             # Request MTU 512 (nếu Bleak hỗ trợ)
#             try:
#                 mtu = await client.request_mtu(512)
#                 logging.debug(f"Step 2: MTU set to {mtu} for write")
#             except Exception as e:
#                 logging.warning(f"Step 2: Failed to request MTU: {e}")

#             # Step 3: Đọc Device ID từ characteristic thật
#             try:
#                 dev_id_bytes = await client.read_gatt_char(DEV_ID_UUID)
#                 dev_id = dev_id_bytes.decode("utf-8")
#                 logging.debug(f"Step 3: Read Device ID: {dev_id}")
#             except Exception as e:
#                 logging.error(f"Step 3: Failed to read Device ID: {e}")
#                 return False  # Không tiếp tục nếu không đọc được device ID

#             # Step 4: Discover service và characteristic config
#             services = await client.get_services()
#             service = next((s for s in services if s.uuid == SERVICE_UUID), None)
#             if not service:
#                 logging.error(f"Step 4: Service {SERVICE_UUID} not found on {address}")
#                 return False
#             char = next((c for c in service.characteristics if c.uuid == CONFIG_UUID), None)
#             if not char:
#                 logging.error(f"Step 4: Config characteristic {CONFIG_UUID} not found on {address}")
#                 return False

#             # Step 5: Ghi config chunked với log nội dung từng chunk
#             data_bytes = (config_data + "##END##").encode("utf-8")
#             chunks = [data_bytes[i:i+chunk_size] for i in range(0, len(data_bytes), chunk_size)]

#             for idx, chunk in enumerate(chunks):
#                 success = await client.write_gatt_char(char, chunk, response=True)
#                 if not success:
#                     logging.error(f"Step 5: Failed to write chunk {idx+1}")
#                     return False
#                 logging.debug(
#                     f"Step 5: Chunk {idx+1}/{len(chunks)} written, "
#                     f"length={len(chunk)}, content={chunk.decode('utf-8', errors='ignore')}"
#                 )
#                 await asyncio.sleep(0.05)  # delay nhỏ giữa các chunk

#             logging.info(f"Step 6: Config write complete for {address} (Device ID: {dev_id})")
#             return True

#     except Exception as e:
#         logging.error(f"Step 0: Failed to write config to {address}: {e}")
#         return False
async def read_device_detail(address: str, timeout: float = 5.0):
    """
    Đọc Device ID từ BLE device giống Android BLEManager.
    Nếu characteristic là notify only, sẽ subscribe và nhận giá trị.
    """
    try:
        async with BleakClient(address) as client:
            logging.debug(f"Step 1: Connected to {address}")

            # Chờ một chút để device ổn định
            await asyncio.sleep(0.2)

            # Bleak mới không còn request_mtu()
            # Nếu cần chunk lớn, xem dev_char.max_write_without_response_size

            # Discover services
            services = await client.get_services()
            service = next((s for s in services if s.uuid.lower() == SERVICE_UUID.lower()), None)
            if not service:
                logging.error(f"Step 2: Service {SERVICE_UUID} not found")
                return None
            logging.debug(f"Step 2: Service found: {service.uuid}")

            # Tìm Device ID characteristic
            dev_char = next((c for c in service.characteristics if c.uuid.lower() == DEV_ID_UUID.lower()), None)
            if not dev_char:
                logging.error(f"Step 3: Device ID characteristic {DEV_ID_UUID} not found")
                return None
            logging.debug(f"Step 3: Device ID characteristic found: {dev_char.uuid}")

            dev_id_result = None

            # Nếu characteristic hỗ trợ notify, subscribe
            if "notify" in dev_char.properties:
                logging.debug("Step 4: Characteristic is notify, subscribing...")

                def notification_handler(sender, data):
                    nonlocal dev_id_result
                    dev_id_result = data.decode("utf-8")
                    logging.debug(f"Step 4: Notification received: {dev_id_result}")

                await client.start_notify(dev_char.uuid, notification_handler)
                await asyncio.sleep(timeout)  # chờ notification
                await client.stop_notify(dev_char.uuid)

            # Nếu characteristic hỗ trợ read, đọc trực tiếp
            elif "read" in dev_char.properties:
                logging.debug("Step 4: Characteristic is readable, reading value...")
                data_bytes = await client.read_gatt_char(dev_char.uuid)
                dev_id_result = data_bytes.decode("utf-8")
                logging.debug(f"Step 4: Read value: {dev_id_result}")

            else:
                logging.error("Step 4: Characteristic không hỗ trợ read hoặc notify")
                return None

            logging.info(f">>> FINAL DEVICE ID <<< --- '{dev_id_result}'")
            return dev_id_result

    except BleakError as e:
        logging.error(f"BLE error: {e}")
        return None
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        return None



# ---------------------- WebSocket Client Handler ----------------------
async def handle_client(websocket):
    logging.info(f"Client connected: {websocket.remote_address}")
    connected_clients.add(websocket)
    try:
        async for message in websocket:
            logging.debug(f"Received message: {message}")
            data = json.loads(message)
            cmd = data.get("cmd")

            if cmd == "scan":
                devices = await scan_devices()
                response = json.dumps({"type": "scan_result", "devices": devices})
                await websocket.send(response)

            elif cmd == "detail":
                address = data.get("address")
                if not address:
                    await websocket.send(json.dumps({"type": "error", "message": "Missing device address"}))
                    continue
                dev_id = await read_device_detail(address)
                if dev_id:
                    response = json.dumps({"type": "device_detail", "address": address, "device_id": dev_id})
                else:
                    response = json.dumps({"type": "error", "message": f"Failed to read DEV ID for {address}"})
                await websocket.send(response)

            elif cmd == "write_config":
                address = data.get("address")
                config_data = data.get("config")
                if not address or config_data is None:
                    await websocket.send(json.dumps({"type": "error", "message": "Missing address or config"}))
                    continue
                success = await write_config_to_device(address, config_data)
                response = json.dumps({
                    "type": "write_config_result",
                    "address": address,
                    "success": success
                })
                await websocket.send(response)

            else:
                await websocket.send(json.dumps({"type": "error", "message": f"Unknown command: {cmd}"}))

    except websockets.ConnectionClosed:
        logging.info(f"Client disconnected: {websocket.remote_address}")
    except Exception as e:
        logging.error(f"Error in handle_client: {e}")
    finally:
        connected_clients.remove(websocket)
        logging.debug(f"Client removed from connected_clients: {websocket.remote_address}")

# ---------------------- Start WebSocket Server ----------------------
async def main():
    try:
        async with websockets.serve(handle_client, "localhost", 8765):
            logging.info("✅ WebSocket BLE bridge running at ws://localhost:8765")
            await asyncio.Future()  # run forever
    except Exception as e:
        logging.error(f"Error starting WebSocket server: {e}")

if __name__ == "__main__":
    logging.info("Starting BLE backend...")
    asyncio.run(main())
