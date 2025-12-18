import ChatWidget from './chat_widget/ChatWidget'
import './App.css'

function App() {
  return (
    <div className="app-container">
      <h1>Example Website</h1>
      <p>This demonstrates the Schengen Visa Chatbot embedded in a React app.</p>
      
      <div className="widget-container">
        <ChatWidget />
      </div>
    </div>
  )
}

export default App
