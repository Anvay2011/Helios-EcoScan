import React, { useState, useEffect, useRef } from 'react';
import './App.css';

export default function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [feature, setFeature] = useState("plant");
  const [result, setResult] = useState("");
  const [loading, setLoading] = useState(false);
  const [imagePreview, setImagePreview] = useState(null);
  const [weatherData, setWeatherData] = useState(null);

  const videoRef = useRef();
  const fileInputRef = useRef(null); // ✅ fix added

  useEffect(() => {
    navigator.mediaDevices.getUserMedia({ video: true })
      .then(stream => {
        videoRef.current.srcObject = stream;
      })
      .catch(() => {
        alert("⚠️ Webcam not accessible. Please check permissions or device.");
      });

    fetch("http://localhost:8000/weather/")
      .then(res => res.json())
      .then(data => setWeatherData(data));
  }, []);

  const captureFromWebcam = async () => {
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth;
    canvas.height = videoRef.current.videoHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(videoRef.current, 0, 0);
    const dataUrl = canvas.toDataURL("image/jpeg");

    setImagePreview(dataUrl);
    setLoading(true);

    const res = await fetch("http://localhost:8000/capture/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: dataUrl, feature: feature })
    });

    const data = await res.json();
    setResult(data.result);
    setLoading(false);
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    setSelectedFile(file);
    setImagePreview(URL.createObjectURL(file));
  };

  const handleUpload = async () => {
    if (!selectedFile) return alert("Please upload a file first.");

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("feature", feature);

    setLoading(true);

    try {
      const res = await fetch('http://localhost:8000/analyze/', {
        method: 'POST',
        body: formData
      });

      const data = await res.json();
      setResult(data.result);
    } catch (err) {
      setResult("Error processing image.");
    }

    setLoading(false);
    fileInputRef.current.value = null;
    setSelectedFile(null);
    setImagePreview(null);
  };

  return (
    <div className="App">
      <h1>EcoScan 🌱</h1>

      <div className="form-group">
        <select value={feature} onChange={e => setFeature(e.target.value)}>
          <option value="plant">🌿 Plant Care</option>
          <option value="bill">🧾 Bill Check</option>
          <option value="product">📦 Product Check</option>
        </select>

        <input type="file" ref={fileInputRef} onChange={handleFileChange} />
        <button onClick={handleUpload} disabled={loading}>
          {loading ? 'Analyzing...' : 'Analyze File'}
        </button>

        <video ref={videoRef} autoPlay playsInline muted className="webcam-feed" />
        <button onClick={captureFromWebcam} disabled={loading}>
          {loading ? 'Analyzing...' : 'Capture From Webcam'}
        </button>
      </div>

      {imagePreview && (
        <div className="image-preview">
          <img src={imagePreview} alt="Preview" />
        </div>
      )}

      {result && (
        <div className="result-container">
          <div dangerouslySetInnerHTML={{ __html: result }} />
        </div>
      )}

      {weatherData && (
        <div className="weather-box">
          <p><strong>Weather:</strong> {weatherData.icon} {weatherData.description}</p>
          <p><strong>Temperature:</strong> {weatherData.temperature}°C</p>
          <p><strong>Moisture:</strong> {weatherData.moisture}</p>
          <p><strong>Advice:</strong> {weatherData.recommendation}</p>
        </div>
      )}

      <ChatBot />
    </div>
  );
}

function ChatBot() {
  const [input, setInput] = useState('');
  const [response, setResponse] = useState('');
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef(null);

  const handleSend = async () => {
    if (!input.trim()) return alert("Type or speak something first.");
    const res = await fetch('http://localhost:8000/chat/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: input })
    });

    const data = await res.json();
    setResponse(data.result);
    setInput('');  // 👉 clears the textbox!
  };

  const handleSpeak = async () => {
    if (!response) return;

    try {
      const res = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/EXAVITQu4vr4xnSDxMaL`, {
        method: 'POST',
        headers: {
          'Accept': 'audio/mpeg',
          'Content-Type': 'application/json',
          'xi-api-key': 'YOUR_ELEVENLABS_API_KEY'
        },
        body: JSON.stringify({ text: response })
      });

      if (!res.ok) {
        throw new Error('Failed to fetch audio.');
      }

      const audioBlob = await res.blob();
      const audioUrl = URL.createObjectURL(audioBlob);
      const audio = new Audio(audioUrl);
      audio.play();
    } catch (err) {
      console.error(err);
      alert('Failed to play audio.');
    }
  };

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
    <div className="chatbox">
      <h2>EcoChat 💬</h2>
      <textarea
        placeholder="Ask anything about sustainability..."
        value={input}
        rows={3}
        onChange={(e) => setInput(e.target.value)}
      />
      <div className="chatbox-buttons">
        <button onClick={handleSend}>Ask</button>
        <button onClick={toggleListening}>
          {listening ? '🛑 Stop Listening' : '🎧 Start Listening'}
        </button>
        <button onClick={handleSpeak}>🔊 Speak Out</button>
      </div>
      {response && (
        <div className="result-container" style={{ marginTop: '1rem' }}>
          {response}
        </div>
      )}
    </div>
  );
}
