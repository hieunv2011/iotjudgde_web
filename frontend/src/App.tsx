import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import BLEBridge from "./pages/BLEBridge";
import DeviceDetail from "./pages/DeviceDetail";

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<BLEBridge />} />
        <Route path="/device/:address" element={<DeviceDetail />} />
      </Routes>
    </Router>
  );
}

export default App;
