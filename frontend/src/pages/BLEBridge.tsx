import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Table, Button, Card, Space, Tag, message } from "antd";
import type { ColumnsType } from "antd/es/table";

interface BLEDevice {
  name: string;
  address: string;
}

export default function BLEBridge() {
  const [devices, setDevices] = useState<BLEDevice[]>([]);
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [scanning, setScanning] = useState(false);

  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8765");

    ws.onopen = () => {
      setSocket(ws);
      setIsConnected(true);
      message.success("Kết nối đến BLE bridge");
    };

    ws.onclose = () => {
      setIsConnected(false);
      message.warning("Đã ngắt kết nối BLE bridge");
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "scan_result") {
          setDevices(msg.devices || []);
          setScanning(false);
          message.success("Hoàn thành quét thiết bị");
        }
      } catch (err) {
        // ignore non-json messages
      }
    };

    ws.onerror = (e) => {
      console.error("WebSocket error", e);
      message.error("Lỗi kết nối WebSocket");
    };

    return () => {
      try {
        ws.close();
      } catch (e) {
        // noop
      }
    };
  }, []);

  const handleScan = () => {
    if (socket && isConnected) {
      setScanning(true);
      socket.send(JSON.stringify({ cmd: "scan" }));
      message.loading({ content: "Đang quét...", key: "scanning" });
    } else {
      message.error("Chưa kết nối tới backend BLE bridge");
    }
  };

  const handleConnect = (record: BLEDevice) => {
    if (socket && isConnected) {
      socket.send(JSON.stringify({ cmd: "connect", address: record.address }));
      message.info(`Đang kết nối tới ${record.name || record.address}`);
    } else {
      message.error("Chưa kết nối tới backend BLE bridge");
    }
  };

  const columns = useMemo<ColumnsType<BLEDevice>>(
    () => [
      {
        title: "Tên thiết bị",
        dataIndex: "name",
        key: "name",
        render: (val: string, record: BLEDevice) => (
          <Link to={`/device/${record.address}`}>
            <strong>{val || "(Không tên)"}</strong>
          </Link>
        ),
      },
      {
        title: "Địa chỉ",
        dataIndex: "address",
        key: "address",
        render: (val: string) => <Tag>{val}</Tag>,
      },
      {
        title: "",
        dataIndex: "device_id",
        key: "device_id",
        render: (val: string) => <Tag color="blue">{val}</Tag>,
      },
    ],
    [socket, isConnected]
  );

  return (
    <Card title="BLE Bridge (Python WebSocket)" style={{ margin: 20 }}>
      <Space style={{ marginBottom: 12 }}>
        <Button type="primary" onClick={handleScan} loading={scanning}>
          🔍 Quét thiết bị
        </Button>
        <Tag color={isConnected ? "green" : "red"}>
          {isConnected ? "Đã kết nối BLE Bridge" : "Mất kết nối BLE Bridge"}
        </Tag>
      </Space>

      <Table<BLEDevice>
        dataSource={devices.map((d, i) => ({ ...d, key: `${d.address}-${i}` }))}
        columns={columns}
        pagination={{ pageSize: 8 }}
        locale={{ emptyText: "Không tìm thấy thiết bị" }}
      />
    </Card>
  );
}
