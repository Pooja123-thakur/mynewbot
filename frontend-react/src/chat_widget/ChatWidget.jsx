import React, { useState, useEffect, useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';
import ReactMarkdown from 'react-markdown';
import './ChatWidget.css';

const ChatWidget = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isConnected, setIsConnected] = useState(false);
  const [userId, setUserId] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  
  const ws = useRef(null);
  const messagesEndRef = useRef(null);

  // Initialize User ID
  useEffect(() => {
    let storedUserId = localStorage.getItem('chat_user_id');
    if (!storedUserId) {
      storedUserId = `user_${uuidv4().slice(0, 8)}`;
      localStorage.setItem('chat_user_id', storedUserId);
    }
    setUserId(storedUserId);
  }, []);

  // Initialize WebSocket
  useEffect(() => {
    if (!userId) return;

    // Connect with user_id to maintain session
    const wsUrl = `ws://localhost:8000/ws?user_id=${userId}`;
    ws.current = new WebSocket(wsUrl);

    ws.current.onopen = () => {
      console.log('Connected to Chatbot');
      setIsConnected(true);
    };

    ws.current.onmessage = (event) => {
      const response = JSON.parse(event.data);
      setIsLoading(false);
      
      const newMessage = {
        role: 'assistant',
        content: response.content,
        type: response.type || 'answer'
      };
      
      setMessages(prev => [...prev, newMessage]);
    };

    ws.current.onclose = () => {
      console.log('Disconnected');
      setIsConnected(false);
    };

    ws.current.onerror = (error) => {
      console.error('WebSocket Error:', error);
      setIsConnected(false);
      setIsLoading(false);
    };

    return () => {
      if (ws.current) {
        ws.current.close();
      }
    };
  }, [userId]);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = (e) => {
    e.preventDefault();
    if (!input.trim() || !isConnected) return;

    // Add user message
    const userMsg = { role: 'user', content: input };
    setMessages(prev => [...prev, userMsg]);
    setIsLoading(true);

    // Send to backend
    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify({
        query: input,
        user_id: userId
      }));
    } else {
      console.error('WebSocket is not open');
      // Optional: Try to reconnect logic here
    }

    setInput('');
  };

  return (
    <div className="chat-widget">
      <div className="chat-header">
        <h3>🇪🇺 Schengen Visa Assistant</h3>
        <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`} 
              title={isConnected ? "Connected" : "Disconnected"}>
        </span>
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="welcome-message">
            <p>👋 Hello! I can help you with Schengen Visa questions.</p>
          </div>
        )}
        
        {messages.map((msg, index) => (
          <div key={index} className={`message ${msg.role} ${msg.type || ''}`}>
            <div className="message-content">
              {msg.type === 'clarification' && <div className="msg-label">🤔 Clarification needed:</div>}
              {msg.type === 'error' && <div className="msg-label">❌ Error:</div>}
              <ReactMarkdown>{msg.content}</ReactMarkdown>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="message assistant loading">
            <div className="typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form className="chat-input-form" onSubmit={sendMessage}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={isConnected ? "Type your question..." : "Connecting..."}
          disabled={!isConnected || isLoading}
        />
        <button type="submit" disabled={!input.trim() || !isConnected || isLoading}>
          Run
        </button>
      </form>
    </div>
  );
};

export default ChatWidget;
