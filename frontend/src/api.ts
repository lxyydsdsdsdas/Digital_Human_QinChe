const API_BASE_URL = 'http://127.0.0.1:5000';

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  audioUrl?: string;
  sticker?: string;
}

export interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
  createdAt: number;
  updatedAt: number;
}

const CHAT_HISTORY_KEY = 'chat_history';

function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).substr(2);
}

function getChatHistory(): ChatSession[] {
  const data = localStorage.getItem(CHAT_HISTORY_KEY);
  return data ? JSON.parse(data) : [];
}

function saveChatHistory(sessions: ChatSession[]): void {
  localStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(sessions));
}

function createNewSession(): ChatSession {
  return {
    id: generateId(),
    title: '新对话',
    messages: [],
    createdAt: Date.now(),
    updatedAt: Date.now()
  };
}

function getAudioUrl(path: string): string {
  if (path.startsWith('http')) {
    return path;
  }
  const filename = path.split('/').pop() || path;
  return `${API_BASE_URL}/api/audio/stream/${filename}`;
}

export interface HistoryMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  audio_url?: string;
  sticker?: string;
}

export interface HistoryResponse {
  messages: HistoryMessage[];
  total: number;
  has_more: boolean;
  offset: number;
  limit: number;
}

export interface GifResult {
  id: string;
  title: string;
  preview: string;
  preview_width: number;
  preview_height: number;
  url: string;
  width: number;
  height: number;
}

export interface GifSearchResponse {
  results: GifResult[];
  error?: string;
}

export interface SavedGif {
  id: string;
  title: string;
  url: string;
}

export interface SavedGifsResponse {
  gifs: SavedGif[];
  error?: string;
}

export interface SaveGifResponse {
  success: boolean;
  filename?: string;
  url?: string;
  error?: string;
}

export interface ContactsResponse {
  contacts: ContactData[];
  error?: string;
}

export interface ContactData {
  id: string;
  name: string;
  avatar: string;
  avatarUrl?: string;
  sessionId: string;
}

export interface UploadAvatarResponse {
  success: boolean;
  url?: string;
  error?: string;
}

export interface UserProfile {
  name: string;
  avatarUrl?: string;
}

export interface UserProfileResponse {
  profile: UserProfile;
  error?: string;
}

export interface DiaryEmotionSnapshot {
  trust: number;
  intimacy: number;
  reliance: number;
  commitment: number;
}

export interface DiaryMeta {
  date: string;
  stage: string;
  emotion_snapshot: DiaryEmotionSnapshot;
}

export interface DiaryEntry {
  date: string;
  content: string;
  emotion_snapshot: DiaryEmotionSnapshot;
  stage: string;
  generated_at: string;
}

export interface Moment {
  id: string;
  date: string;
  type: 'emotional' | 'news';
  content: string;
  image_url: string | null;
  created_at: string;
}

export interface ConfigData {
  anthropic_api_key: string;
  runninghub_api_key: string;
  qianwen_api_key: string;
}

export interface ConfigResponse {
  anthropic_api_key?: string;
  runninghub_api_key?: string;
  qianwen_api_key?: string;
  error?: string;
}

export interface SaveConfigResponse {
  success: boolean;
  updated?: string[];
  message?: string;
  error?: string;
}

export const api = {
  async getSessions(): Promise<ChatSession[]> {
    return getChatHistory();
  },

  async getSession(sessionId: string): Promise<ChatSession | null> {
    const sessions = getChatHistory();
    return sessions.find(s => s.id === sessionId) || null;
  },

  async getHistory(sessionId: string, offset: number = 0, limit: number = 20): Promise<HistoryResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/history?session_id=${encodeURIComponent(sessionId)}&offset=${offset}&limit=${limit}`);
      const data = await response.json();
      return {
        messages: data.messages || [],
        total: data.total || 0,
        has_more: data.has_more || false,
        offset: data.offset || offset,
        limit: data.limit || limit
      };
    } catch (error) {
      console.error('Failed to get history:', error);
      return { messages: [], total: 0, has_more: false, offset, limit };
    }
  },

  async createSession(): Promise<ChatSession> {
    const sessions = getChatHistory();
    const newSession = createNewSession();
    sessions.unshift(newSession);
    saveChatHistory(sessions);
    return newSession;
  },

  async deleteSession(sessionId: string): Promise<void> {
    const sessions = getChatHistory();
    const filtered = sessions.filter(s => s.id !== sessionId);
    saveChatHistory(filtered);
  },

  async clearSession(sessionId: string): Promise<void> {
    const sessions = getChatHistory();
    const index = sessions.findIndex(s => s.id === sessionId);
    if (index !== -1) {
      sessions[index].messages = [];
      sessions[index].updatedAt = Date.now();
      saveChatHistory(sessions);
    }
  },

  async sendMessage(content: string, sessionId: string, generateAudio: boolean = false, imageUrl?: string): Promise<Message> {
    const userMessage: Message = {
      id: generateId(),
      role: 'user',
      content,
      imageUrl,
      timestamp: Date.now()
    };

    const sessions = getChatHistory();
    let session = sessions.find(s => s.id === sessionId);

    if (!session) {
      session = createNewSession();
      session.id = sessionId;
      sessions.unshift(session);
    }

    session.messages.push(userMessage);
    session.updatedAt = Date.now();

    if (session.messages.length === 1) {
      session.title = content.slice(0, 20) + (content.length > 20 ? '...' : '');
    }

    saveChatHistory(sessions);

    try {
      const body: Record<string, unknown> = {
        message: content,
        session_id: sessionId,
        generate_audio: generateAudio
      };
      if (imageUrl) {
        body.gif_url = imageUrl;
      }
      const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        throw new Error('Chat request failed');
      }

      const data = await response.json();

      const assistantMessage: Message = {
        id: generateId(),
        role: 'assistant',
        content: data.response || data.message || JSON.stringify(data),
        timestamp: Date.now(),
        audioUrl: data.audio_url ? getAudioUrl(data.audio_url) : undefined,
        sticker: data.sticker || undefined
      };

      const updatedSessions = getChatHistory();
      const targetSession = updatedSessions.find(s => s.id === sessionId);
      if (targetSession) {
        targetSession.messages.push(assistantMessage);
        targetSession.updatedAt = Date.now();
        saveChatHistory(updatedSessions);
      }

      return assistantMessage;
    } catch (error) {
      const errorMessage: Message = {
        id: generateId(),
        role: 'assistant',
        content: '抱歉，发生了错误: ' + (error instanceof Error ? error.message : '未知错误'),
        timestamp: Date.now()
      };

      const sessions = getChatHistory();
      const targetSession = sessions.find(s => s.id === sessionId);
      if (targetSession) {
        targetSession.messages.push(errorMessage);
        saveChatHistory(sessions);
      }

      return errorMessage;
    }
  },

  async chatStream(message: string, sessionId: string, onChunk: (content: string) => void): Promise<string> {
    const response = await fetch(`${API_BASE_URL}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, session_id: sessionId, stream: true })
    });

    if (!response.ok) {
      throw new Error('Chat request failed');
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No response body');
    }

    const decoder = new TextDecoder();
    let fullContent = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value, { stream: true });
      fullContent += chunk;
      onChunk(chunk);
    }

    return fullContent;
  },

  async searchGifs(query: string, limit: number = 20): Promise<GifSearchResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/search-gifs?q=${encodeURIComponent(query)}&limit=${limit}`);
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to search gifs:', error);
      return { results: [], error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async saveGif(url: string, title: string = ''): Promise<SaveGifResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/save-gif`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, title })
      });
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to save gif:', error);
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async uploadLocalEmoji(imageData: string, filename: string): Promise<SaveGifResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/upload-local-emoji`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageData, filename })
      });
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to upload local emoji:', error);
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getSavedGifs(): Promise<SavedGifsResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/saved-gifs`);
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to get saved gifs:', error);
      return { gifs: [], error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getContacts(): Promise<ContactsResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/contacts`);
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to get contacts:', error);
      return { contacts: [], error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async saveContacts(contacts: ContactData[]): Promise<{ success: boolean; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/contacts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contacts })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to save contacts:', error);
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async uploadAvatar(imageData: string, contactId: string): Promise<UploadAvatarResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/upload-avatar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageData, contactId })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to upload avatar:', error);
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getUserProfile(): Promise<UserProfileResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/user-profile`);
      const data = await response.json();
      return data;
    } catch (error) {
      console.error('Failed to get user profile:', error);
      return { profile: { name: '我', avatarUrl: undefined }, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async saveUserProfile(profile: UserProfile): Promise<{ success: boolean; profile?: UserProfile; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/user-profile`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile })
      });
      return await response.json();
    } catch (error) {
      console.error('Failed to save user profile:', error);
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getDiaryList(): Promise<{ entries: DiaryMeta[]; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/diary`);
      return await response.json();
    } catch (error) {
      return { entries: [], error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getDiaryEntry(date: string): Promise<{ entry: DiaryEntry | null; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/diary/${date}`);
      return await response.json();
    } catch (error) {
      return { entry: null, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async generateDiary(date: string): Promise<{ entry: DiaryEntry | null; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/diary/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date })
      });
      return await response.json();
    } catch (error) {
      return { entry: null, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getMoments(offset = 0, limit = 20): Promise<{ moments: Moment[]; total: number; has_more: boolean; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/moments?offset=${offset}&limit=${limit}`);
      return await response.json();
    } catch (error) {
      return { moments: [], total: 0, has_more: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async generateMoment(): Promise<{ moment: Moment | null; error?: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/moments/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      return await response.json();
    } catch (error) {
      return { moment: null, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async getConfig(): Promise<ConfigResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/config`);
      return await response.json();
    } catch (error) {
      return { error: error instanceof Error ? error.message : 'Unknown error' };
    }
  },

  async saveConfig(config: Partial<ConfigData>): Promise<SaveConfigResponse> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config)
      });
      return await response.json();
    } catch (error) {
      return { success: false, error: error instanceof Error ? error.message : 'Unknown error' };
    }
  }
};

export { API_BASE_URL };