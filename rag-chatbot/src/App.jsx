import { useState, useRef, useEffect } from "react";
import axios from "axios";
import ReactMarkdown from "react-markdown";
import "./App.css";

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [uploadedFile, setUploadedFile] = useState(null);
  const chatBoxRef = useRef(null);

  useEffect(() => {
    if (chatBoxRef.current) {
      chatBoxRef.current.scrollTop = chatBoxRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const sendMessage = async () => {
    if (!question.trim()) return;

    const newMessages = [...messages, { role: "user", content: question }];
    setMessages(newMessages);
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append("question", question);

      const res = await axios.post("http://127.0.0.1:8000/ask/", formData);
      const data = res.data;

      // Use Markdown-ready content from API
      const markdownContent = data.answer || "No answer available.";

      const structuredMessage = {
        role: "assistant",
        question: data.question || question,
        content: markdownContent,
        status: data.status || "success",
        sources: data.source_pages || [],
      };

      setMessages([...newMessages, structuredMessage]);
    } catch (error) {
      setMessages([
        ...newMessages,
        {
          role: "assistant",
          question,
          content: "Server error!",
          status: "error",
        },
      ]);
    }

    setQuestion("");
    setLoading(false);
  };

  const uploadPDF = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setUploadedFile(file.name);
    const formData = new FormData();
    formData.append("file", file);

    await axios.post("http://127.0.0.1:8000/upload/", formData);
    alert("PDF uploaded successfully!");
  };

  return (
    <div className="chat-container">
      <div className="bg-orb orb-1"></div>
      <div className="bg-orb orb-2"></div>
      <div className="bg-orb orb-3"></div>

      <div className="header">
        <div className="header-left">
          <div className="bot-avatar">
            <span>🤖</span>
            <div className="online-dot"></div>
          </div>
          <div className="header-info">
            <h2>RAG Assistant</h2>
            <span className="header-status">● Online</span>
          </div>
        </div>
        <div className="header-actions">
          <label className="upload-btn">
            <span>📎 {uploadedFile ? uploadedFile.slice(0, 15) + "…" : "Upload PDF"}</span>
            <input type="file" onChange={uploadPDF} hidden />
          </label>
          <button className="minimize-btn" onClick={() => setMinimized(!minimized)}>
            {minimized ? "⬆" : "⬇"}
          </button>
        </div>
      </div>

      {!minimized && (
        <div className="chat-box" ref={chatBoxRef}>
          {messages.length === 0 && (
            <div className="empty-state">
              <div className="empty-icon">💬</div>
              <p>Upload a PDF and start asking questions!</p>
            </div>
          )}

          {messages.map((msg, index) => (
            <div
              key={index}
              className={`message ${msg.role === "user" ? "user" : "assistant"}`}
            >
              {msg.role === "assistant" ? (
                <>
                  <div className="assistant-avatar">🤖</div>
                  <div className="bubble assistant-bubble">
                    <div className="question">❓ {msg.question}</div>
                    <div className="answer">
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    </div>

                    {msg.sources && msg.sources.length > 0 && (
                      <div className="sources">
                        📄 Sources: {msg.sources.join(", ")}
                      </div>
                    )}

                    <div className={`status ${msg.status === "error" ? "status-error" : ""}`}>
                      🚦 Status: {msg.status}
                    </div>
                  </div>
                </>
              ) : (
                <div className="bubble user-bubble">
                  <div className="user-msg">🗨️ {msg.content}</div>
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="message assistant">
              <div className="assistant-avatar">🤖</div>
              <div className="bubble assistant-bubble typing-bubble">
                <span></span><span></span><span></span>
              </div>
            </div>
          )}
        </div>
      )}

      {!minimized && (
        <div className="input-box">
          <input
            type="text"
            value={question}
            placeholder="Ask something about the document..."
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendMessage()}
          />
          <button onClick={sendMessage} disabled={loading}>
            {loading ? "⏳" : "➤"}
          </button>
        </div>
      )}
    </div>
  );
}

export default App;