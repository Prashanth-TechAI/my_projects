document.addEventListener("DOMContentLoaded", function() {
  // Force logout on refresh:
  localStorage.removeItem("companyId");

  const loginContainer = document.getElementById("login-container");
  const companyInput = document.getElementById("company-input");
  const loginBtn = document.getElementById("login-btn");
  
  const landingHeader = document.getElementById("landing-header");
  const chatIcon = document.getElementById("chat-icon");
  const chatDrawer = document.getElementById("chat-drawer");
  const closeChat = document.getElementById("close-chat");
  const sendBtn = document.getElementById("send-btn");
  const chatInput = document.getElementById("chat-input");
  const chatMessages = document.getElementById("chat-messages");
  const recommendationsDiv = document.getElementById("recommendations");

  // Show login form initially.
  loginContainer.classList.remove("hidden");

  loginBtn.addEventListener("click", async function() {
    const companyId = companyInput.value.trim();
    if (!companyId) return;
    try {
      // Call company select API
      const resp = await fetch('/company/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ company_identifier: companyId })
      });
      if (!resp.ok) {
        const err = await resp.json();
        alert('Login failed: ' + (err.detail || 'Unknown error'));
        return;
      }
      const data = await resp.json();
      console.log('Company selected:', data.message);
      localStorage.setItem("companyId", companyId);
      loginContainer.classList.add("hidden");
      landingHeader.classList.remove("hidden");
      chatIcon.classList.remove("hidden");
    } catch (error) {
      console.error('Error selecting company:', error);
      alert('Error connecting to server.');
    }
  });

  chatIcon.addEventListener("click", function() {
    chatDrawer.classList.add("active");
    chatIcon.style.display = "none";
  });

  closeChat.addEventListener("click", function() {
    chatDrawer.classList.remove("active");
    chatIcon.style.display = "flex";
  });

  function appendMessage(sender, text) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("message", sender);
    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    if (sender === "bot") {
      const logoImg = document.createElement("img");
      logoImg.src = "/static/images/chat-icon.png";
      logoImg.alt = "Bot Logo";
      logoImg.classList.add("bot-logo");
      messageDiv.appendChild(logoImg);
    }
    
    const textSpan = document.createElement("span");
    textSpan.innerHTML = text + `<span class=\"timestamp\">${timestamp}</span>`;
    messageDiv.appendChild(textSpan);
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function showThinking() {
    const thinkingDiv = document.createElement("div");
    thinkingDiv.classList.add("message", "bot", "thinking");
    thinkingDiv.id = "thinkingIndicator";
    
    const thinkingContainer = document.createElement("div");
    thinkingContainer.classList.add("thinking-container");
    
    const logoImg = document.createElement("img");
    logoImg.src = "/static/images/chat-icon.png";
    logoImg.alt = "Bot Logo";
    logoImg.classList.add("bot-logo");
    thinkingContainer.appendChild(logoImg);
    
    const loadingRing = document.createElement("div");
    loadingRing.classList.add("loading-ring");
    thinkingContainer.appendChild(loadingRing);
    
    thinkingDiv.appendChild(thinkingContainer);
    
    const thinkingText = document.createElement("span");
    thinkingText.textContent = "Thinking...";
    thinkingDiv.appendChild(thinkingText);
    
    chatMessages.appendChild(thinkingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function removeThinking() {
    const indicator = document.getElementById("thinkingIndicator");
    if (indicator) indicator.remove();
  }

  function displayRecommendations(recommendations) {
    recommendationsDiv.innerHTML = "";
    if (recommendations && recommendations.length) {
      recommendationsDiv.classList.remove("hidden");
      recommendations.forEach(rec => {
        const recBtn = document.createElement("button");
        recBtn.classList.add("recommendation");
        recBtn.textContent = rec;
        recBtn.addEventListener("click", function() {
          chatInput.value = rec;
          chatInput.focus();
        });
        recommendationsDiv.appendChild(recBtn);
      });
    } else {
      recommendationsDiv.classList.add("hidden");
    }
  }

  async function sendMessage() {
    const message = chatInput.value.trim();
    if (!message) return;
    appendMessage("user", message);
    chatInput.value = "";
    showThinking();
    
    try {
      const resp = await fetch('/chat/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ query: message })
      });
      const data = await resp.json();
      removeThinking();
      appendMessage("bot", data.response || "I'm sorry, no response.");
      displayRecommendations(data.next_questions);
    } catch (error) {
      removeThinking();
      appendMessage("bot", "Error: Unable to reach the server.");
      console.error("Error sending message:", error);
    }
  }

  sendBtn.addEventListener("click", sendMessage);
  chatInput.addEventListener("keypress", function(e) {
    if (e.key === "Enter") sendMessage();
  });
});
