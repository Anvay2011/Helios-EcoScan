import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import axios from 'axios';
import './App.css';

const API = import.meta.env.REACT_APP_API_URL || "http://localhost:8000";

// Results are plain text. Scans saved by older versions still contain <br>.
const toPlainText = (text) => (text || "").replace(/<br\s*\/?>/gi, "\n");

const copyToClipboard = async (text) => {
  try {
    await navigator.clipboard.writeText(toPlainText(text));
    alert("Results copied to clipboard! 📋");
  } catch (err) {
    alert("Could not copy. Select the text and copy it by hand.");
  }
};

export default function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [feature, setFeature] = useState("plant");
  const [result, setResult] = useState("");
  const [weatherData, setWeatherData] = useState(null);
  const [tab, setTab] = useState("scan");
  const [history, setHistory] = useState([]);
  const [uploadPreview, setUploadPreview] = useState(null);
  const [capturePreview, setCapturePreview] = useState(null);
  const [showWebcam, setShowWebcam] = useState(false);
  const [loadingUpload, setLoadingUpload] = useState(false);
  const [loadingCapture, setLoadingCapture] = useState(false);

  // New EcoScan 2.0 states
  const [reminders, setReminders] = useState([]);
  const [dailyTip, setDailyTip] = useState(null);
  const [showReminders, setShowReminders] = useState(false);
  const [showTip, setShowTip] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [isTyping, setIsTyping] = useState(false);

  const videoRef = useRef();
  const fileInputRef = useRef(null);

  // Load initial data
  useEffect(() => {
    fetchWeatherData();
    fetchReminders();
    fetchDailyTip();
    const storedHistory = JSON.parse(localStorage.getItem("ecoScanHistory") || "[]");
    setHistory(storedHistory);
  }, []);

  // Auto-refresh data every 30 seconds to catch completed reminders
  useEffect(() => {
    const interval = setInterval(() => {
      fetchReminders();
      fetchDailyTip();
    }, 30000); // 30 seconds

    return () => clearInterval(interval);
  }, []);

  const fetchWeatherData = async () => {
    try {
      const res = await axios.get(`${API}/weather/`);
      setWeatherData(res.data);
    } catch (error) {
      console.error("Failed to fetch weather:", error);
    }
  };

  const fetchReminders = async () => {
    try {
      const res = await axios.get(`${API}/get-reminders`);
      setReminders(res.data.reminders);
    } catch (error) {
      console.error("Failed to fetch reminders:", error);
    }
  };

  const fetchDailyTip = async () => {
    try {
      const res = await axios.get(`${API}/get-daily-tip`);
      setDailyTip(res.data.error ? null : res.data);
    } catch (error) {
      console.error("Failed to fetch daily tip:", error);
    }
  };

  const deleteReminder = async (reminderId) => {
    try {
      await axios.delete(`${API}/delete-reminder/${reminderId}`);
      setReminders(reminders.filter(r => r.id !== reminderId));
    } catch (error) {
      console.error("Failed to delete reminder:", error);
    }
  };

  const saveToHistory = (entry) => {
    const updated = [entry, ...history];
    setHistory(updated);
    localStorage.setItem("ecoScanHistory", JSON.stringify(updated));
  };

  const clearHistory = () => {
    if (window.confirm("Are you sure you want to clear your scan history?")) {
      setHistory([]);
      localStorage.removeItem("ecoScanHistory");
    }
  };

  // Webcam functions
  const captureFromWebcam = async () => {
    setShowWebcam(true);
    setUploadPreview(null);
    setCapturePreview(null);
    setLoadingCapture(false);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
    } catch (err) {
      console.error("Webcam access denied:", err);
      setLoadingCapture(false);
    }
  };

  const takeSnapshot = async () => {
    if (!videoRef.current) return;

    setLoadingCapture(true);

    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth;
    canvas.height = videoRef.current.videoHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(videoRef.current, 0, 0);
    const dataUrl = canvas.toDataURL("image/jpeg");

    // Turn the camera off now: the video element disappears on the next render.
    videoRef.current.srcObject?.getTracks().forEach(track => track.stop());

    setCapturePreview(dataUrl);
    setShowWebcam(false);

    try {
      const res = await axios.post(`${API}/capture/`, {
        image: dataUrl,
        feature: feature
      });

      setResult(res.data.result);
      saveToHistory({ date: new Date().toLocaleString(), feature, result: res.data.result });
    } catch (err) {
      setResult("Error processing webcam capture.");
    }

    setLoadingCapture(false);
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      setUploadPreview(URL.createObjectURL(file));
      setCapturePreview(null);
      setShowWebcam(false);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return alert("Please upload a file first.");
    setLoadingUpload(true);
    setCapturePreview(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("feature", feature);

    try {
      const res = await axios.post(`${API}/analyze/`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setResult(res.data.result);
      saveToHistory({ date: new Date().toLocaleString(), feature, result: res.data.result });
    } catch (err) {
      setResult("Error processing image.");
    }

    setLoadingUpload(false);
    fileInputRef.current.value = null;
    setSelectedFile(null);
  };

  return (
    <div className="App">
      {/* Sidebar Toggle Buttons */}
      <div className="sidebar-toggles">
        <motion.button
          className="sidebar-toggle reminders-toggle"
          onClick={() => setShowReminders(!showReminders)}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
        >
          🌿 My Reminders
        </motion.button>
        <motion.button
          className="sidebar-toggle tip-toggle"
          onClick={() => setShowTip(!showTip)}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
        >
          ☀️ Tip of the Day
        </motion.button>
      </div>

      {/* Reminders Sidebar */}
      <AnimatePresence>
        {showReminders && (
          <motion.div
            className="sidebar reminders-sidebar"
            initial={{ x: -300, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: -300, opacity: 0 }}
            transition={{ type: "tween", duration: 0.35, ease: "backOut" }}
          >
            <div className="sidebar-header">
              <h3>🌿 My Reminders</h3>
              <button onClick={() => setShowReminders(false)}>✕</button>
            </div>
            <div className="reminders-list">
              {reminders.length === 0 ? (
                <p className="no-reminders">No reminders set</p>
              ) : (
                reminders.map((reminder) => (
                  <motion.div
                    key={reminder.id}
                    className="reminder-item"
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -20 }}
                  >
                    <div className="reminder-content">
                      <p className="reminder-message">{reminder.message}</p>
                      <p className="reminder-time">{reminder.formatted_time}</p>
                    </div>
                    <button
                      className="delete-reminder"
                      onClick={() => deleteReminder(reminder.id)}
                    >
                      🗑️
                    </button>
                  </motion.div>
                ))
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Weather Tip Sidebar */}
      <AnimatePresence>
        {showTip && (
          <motion.div
            className="sidebar tip-sidebar"
            initial={{ x: 300, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 300, opacity: 0 }}
            transition={{ type: "tween", duration: 0.35, ease: "backOut" }}
          >
            <div className="sidebar-header">
              <h3>☀️ Tip of the Day</h3>
              <div>
                <button onClick={fetchDailyTip} className="refresh-tip">🔄</button>
                <button onClick={() => setShowTip(false)}>✕</button>
              </div>
            </div>
            {!dailyTip && <p className="no-reminders">No weather yet. Is the OpenWeather key set?</p>}
            {dailyTip && (
              <motion.div
                className="tip-content"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.2 }}
              >
                <div className="weather-info">
                  <div className="weather-icon">{dailyTip.icon}</div>
                  <div className="weather-details">
                    <p className="weather-type">{dailyTip.weather}</p>
                    <p className="temperature">{dailyTip.temperature}°C</p>
                    <p className="humidity">Humidity: {dailyTip.humidity}%</p>
                  </div>
                </div>
                <div className="tip-text">
                  {dailyTip.tip}
                </div>
              </motion.div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <div className={`main-content ${showReminders ? 'with-left-sidebar' : ''} ${showTip ? 'with-right-sidebar' : ''}`}>
        <header className="app-header">
          <motion.h1
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
          >
            EcoScan 2.0 🌱
          </motion.h1>
          <nav className="tab-nav">
            <motion.button
              onClick={() => setTab("scan")}
              className={tab === "scan" ? "active" : ""}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              📸 Scan
            </motion.button>
            <motion.button
              onClick={() => setTab("history")}
              className={tab === "history" ? "active" : ""}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              📜 History
            </motion.button>
            <motion.button
              onClick={() => setTab("chat")}
              className={tab === "chat" ? "active" : ""}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              💬 EcoChat
            </motion.button>
          </nav>
        </header>

        {tab === "scan" && <PlantCheckScreen
          feature={feature}
          setFeature={setFeature}
          selectedFile={selectedFile}
          setSelectedFile={setSelectedFile}
          uploadPreview={uploadPreview}
          setUploadPreview={setUploadPreview}
          capturePreview={capturePreview}
          setCapturePreview={setCapturePreview}
          showWebcam={showWebcam}
          setShowWebcam={setShowWebcam}
          loadingUpload={loadingUpload}
          setLoadingUpload={setLoadingUpload}
          loadingCapture={loadingCapture}
          setLoadingCapture={setLoadingCapture}
          result={result}
          setResult={setResult}
          weatherData={weatherData}
          videoRef={videoRef}
          fileInputRef={fileInputRef}
          handleFileChange={handleFileChange}
          handleUpload={handleUpload}
          captureFromWebcam={captureFromWebcam}
          takeSnapshot={takeSnapshot}
          saveToHistory={saveToHistory}
        />}

        {tab === "history" && <HistoryScreen history={history} clearHistory={clearHistory} />}

        {tab === "chat" && <EcoChat
          chatMessages={chatMessages}
          setChatMessages={setChatMessages}
          isTyping={isTyping}
          setIsTyping={setIsTyping}
          fetchReminders={fetchReminders}
        />}
      </div>
    </div>
  );
}

// Plant Check Screen Component
function PlantCheckScreen({
  feature, setFeature, selectedFile, setSelectedFile, uploadPreview, setUploadPreview,
  capturePreview, setCapturePreview, showWebcam, setShowWebcam, loadingUpload,
  setLoadingUpload, loadingCapture, setLoadingCapture, result, setResult, weatherData,
  videoRef, fileInputRef, handleFileChange, handleUpload, captureFromWebcam,
  takeSnapshot, saveToHistory
}) {
  return (
    <motion.div
      className="plant-check-container"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <div className="single-column-layout">
        {/* Upload and Capture Section */}
        <motion.div
          className="upload-section glass-card"
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
        >
          <h3>📸 Upload or Capture Plant Image</h3>

          <select
            value={feature}
            onChange={e => setFeature(e.target.value)}
            className="feature-select"
          >
            <option value="plant">🌿 Plant Care</option>
            <option value="bill">🧾 Bill Check</option>
            <option value="product">📦 Product Check</option>
          </select>

          <label
            className="file-dropzone"
            onDragOver={(e) => { e.preventDefault(); e.currentTarget.classList.add('dragging'); }}
            onDragLeave={(e) => { e.preventDefault(); e.currentTarget.classList.remove('dragging'); }}
            onDrop={(e) => {
              e.preventDefault();
              e.currentTarget.classList.remove('dragging');
              const file = e.dataTransfer.files[0];
              if (file) {
                // Manually trigger the handler
                const event = { target: { files: [file] } };
                handleFileChange(event);
                // Also update the hidden input
                if (fileInputRef.current) fileInputRef.current.files = e.dataTransfer.files;
              }
            }}
          >
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileChange}
              className="file-input-hidden"
              accept="image/*"
            />
            <div className="upload-icon">☁️</div>
            <p className="upload-text">Click or drag image here</p>
            <p className="upload-subtext">Supports JPG, PNG, WEBP</p>
            {selectedFile && (
              <span className="selected-file-name">
                📄 {selectedFile.name}
              </span>
            )}
          </label>

          <div className="button-group">
            <motion.button
              className="action-btn upload-btn"
              onClick={handleUpload}
              disabled={loadingUpload}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              {loadingUpload ? <div className="loader"></div> : '📁 Analyze File'}
            </motion.button>

            <motion.button
              className="action-btn capture-btn"
              onClick={captureFromWebcam}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              📷 Capture From Webcam
            </motion.button>
          </div>

          {showWebcam && (
            <motion.div
              className="webcam-container"
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ type: "spring", damping: 20 }}
            >
              <video ref={videoRef} autoPlay playsInline muted className="webcam-feed" />
              <motion.button
                className="action-btn snapshot-btn"
                onClick={takeSnapshot}
                disabled={loadingCapture}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                {loadingCapture ? <div className="loader"></div> : '📸 Take Snapshot'}
              </motion.button>
            </motion.div>
          )}

          {(uploadPreview || capturePreview) && (
            <motion.div
              className="image-preview-container"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
            >
              <img
                src={uploadPreview || capturePreview}
                alt="Preview"
                className="preview-image"
              />
            </motion.div>
          )}
        </motion.div>

        {/* Analysis Results */}
        {result && (
          <motion.div
            className="results-section glass-card"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
          >
            <div className="results-header">
              <h3>🌿 AI Plant Analysis Results</h3>
              <button
                className="copy-results-btn"
                onClick={() => copyToClipboard(result)}
                title="Copy to Clipboard"
              >
                📋 Copy
              </button>
            </div>
            <div className="analysis-result">{toPlainText(result)}</div>
          </motion.div>
        )}

        {/* Weather and Soil Overview */}
        {weatherData && (
          <motion.div
            className="weather-section glass-card"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
          >
            <h3>☀️ Weather & Soil Overview</h3>
            <div className="weather-grid">
              <div className="weather-row">
                <div className="weather-item">
                  <span className="weather-label">Weather</span>
                  <span className="weather-value">{weatherData.icon} {weatherData.description}</span>
                </div>
                <div className="weather-item">
                  <span className="weather-label">Temperature</span>
                  <span className="weather-value">{weatherData.temperature}°C</span>
                </div>
              </div>
              <div className="weather-row">
                <div className="weather-item">
                  <span className="weather-label">Soil Moisture</span>
                  <span className="weather-value">{weatherData.moisture ?? "No sensor"}</span>
                </div>
              </div>
              <div className={`weather-item recommendation ${weatherData.recommendation.includes('overwatered') ? 'warning' :
                weatherData.recommendation.includes('No watering') ? 'good' : ''
                }`}>
                <span className="weather-label">Plant Care Advice</span>
                <span className="weather-value">{weatherData.recommendation}</span>
              </div>
            </div>
          </motion.div>
        )}
      </div>
    </motion.div>
  );
}

// History Screen Component
function HistoryScreen({ history, clearHistory }) {
  return (
    <motion.div
      className="history-container"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <motion.div
        className="glass-card"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.1 }}
      >
        <div className="history-pane-header">
          <h2>📜 Scan History</h2>
          {history.length > 0 && (
            <button className="clear-history-btn" onClick={clearHistory}>
              🗑️ Clear All
            </button>
          )}
        </div>
        {history.length === 0 && (
          <motion.p
            className="no-history"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.3 }}
          >
            No scans yet. Start by uploading or capturing an image!
          </motion.p>
        )}
        <div className="history-list">
          {history.map((h, i) => (
            <motion.div
              key={i}
              className="history-item"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 * i }}
            >
              <div className="history-header">
                <span className="history-date">{h.date}</span>
                <span className="history-feature">{h.feature}</span>
              </div>
              <div className="history-result">{toPlainText(h.result)}</div>
            </motion.div>
          ))}
        </div>
      </motion.div>
    </motion.div>
  );
}

// EcoChat Component
function EcoChat({ chatMessages, setChatMessages, isTyping, setIsTyping, fetchReminders }) {
  const [input, setInput] = useState('');
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef(null);
  const chatEndRef = useRef(null);

  const scrollToBottom = () => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages]);

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.lang = 'en-US';
      recognition.continuous = true;
      recognition.interimResults = true;

      recognition.onresult = (event) => {
        let transcript = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          transcript += event.results[i][0].transcript;
        }
        setInput(transcript);
      };

      recognition.onerror = () => setListening(false);
      recognition.onend = () => setListening(false);
      recognitionRef.current = recognition;
    }
  }, []);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage = { type: 'user', content: input, timestamp: new Date() };
    setChatMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsTyping(true);

    try {
      const res = await axios.post(`${API}/chat/`, {
        message: input
      });

      const botMessage = { type: 'bot', content: res.data.result, timestamp: new Date() };
      setChatMessages(prev => [...prev, botMessage]);

      // Use structured flag from backend to refresh reminders immediately
      if (res.data && res.data.scheduled) {
        fetchReminders();
      }
    } catch (error) {
      const errorMessage = { type: 'bot', content: "Sorry, I couldn't process your request right now.", timestamp: new Date() };
      setChatMessages(prev => [...prev, errorMessage]);
    }

    setIsTyping(false);
  };

  const toggleListening = () => {
    if (!recognitionRef.current) return alert("Speech Recognition not supported");
    if (listening) {
      recognitionRef.current.stop();
      setListening(false);
    } else {
      recognitionRef.current.start();
      setListening(true);
    }
  };

  return (
    <motion.div
      className="ecochat-container"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <motion.div
        className="chat-container glass-card"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.1 }}
      >
        <div className="chat-header">
          <h2>💬 EcoChat — Talk to Your Plant Assistant</h2>
        </div>

        <div className="chat-messages">
          {chatMessages.length === 0 && (
            <motion.div
              className="welcome-message"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.3 }}
            >
              <div className="welcome-icon">🌱</div>
              <h4>Welcome to EcoChat!</h4>
              <p>I'm your personal sustainability assistant. You can:</p>
              <ul className="welcome-list">
                <li>Ask for plant care advice 🌿</li>
                <li>Learn about green living 🌍</li>
                <li>Schedule watering reminders 💧</li>
              </ul>
              <div className="example-query">
                <span>Try saying:</span>
                <code>"Remind me to water the cacti in 2 hours"</code>
              </div>
            </motion.div>
          )}

          {chatMessages.map((message, index) => (
            <motion.div
              key={index}
              className={`message ${message.type}-message`}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 }}
            >
              <div className="message-bubble">
                <p>{message.content}</p>
                <span className="message-time">
                  {message.timestamp.toLocaleTimeString()}
                </span>
              </div>
            </motion.div>
          ))}

          {isTyping && (
            <motion.div
              className="message bot-message"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
            >
              <div className="message-bubble typing-bubble">
                <div className="typing-indicator">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </motion.div>
          )}

          <div ref={chatEndRef} />
        </div>

        <div className="chat-input-container">
          <div className="chat-input">
            <textarea
              placeholder="Type: Water the plant at 7:30 PM"
              value={input}
              rows={2}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && !e.shiftKey && handleSend()}
            />
            <div className="input-buttons">
              <motion.button
                className="voice-btn"
                onClick={toggleListening}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                {listening ? '🛑' : '🎤'}
              </motion.button>
              <motion.button
                className="send-btn"
                onClick={handleSend}
                disabled={!input.trim()}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                Send
              </motion.button>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}