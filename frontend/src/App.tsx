import { useState, useEffect, useRef } from 'react';
import { api, API_BASE_URL, GifResult, SavedGif, DiaryMeta, DiaryEntry, Moment } from './api';
import ReactMarkdown from 'react-markdown';
import EmojiPicker, { EmojiClickData, Categories, Theme } from 'emoji-picker-react';

interface Message {
  id?: string;
  role: 'user' | 'assistant';
  content: string;
  imageUrl?: string;
  imageDescription?: string;
  attachments?: string[];
  timestamp?: number;
  audioUrl?: string;
  sticker?: string;
}

interface Session {
  id: string;
  title: string;
  messages: Message[];
  createdAt: number;
  updatedAt: number;
}

interface Contact {
  id: string;
  name: string;
  avatar: string;
  avatarUrl?: string;
  sessionId: string;
}

function App() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [currentContactId, setCurrentContactId] = useState<string>('ai-assistant');
  const [inputValue, setInputValue] = useState('');
  const [activeNav, setActiveNav] = useState<'chat' | 'contacts' | 'discover' | 'me' | 'settings' | 'diary' | 'moments'>('chat');
  const [aiAssistantMessages, setAiAssistantMessages] = useState<Message[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [hasMoreHistory, setHasMoreHistory] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const chatListRef = useRef<HTMLDivElement>(null);

  const chatEndRef = useRef<HTMLDivElement>(null!);
  const shouldScrollInstantRef = useRef(false);
  const pendingScrollTopRef = useRef<number | null>(null);
  const [chatBgImages, setChatBgImages] = useState<Record<string, string>>({});
  const [showChatMenu, setShowChatMenu] = useState(false);
  const [showSidebar, setShowSidebar] = useState(true);
  const backgroundInputRef = useRef<HTMLInputElement>(null);
  const [playingAudioId, setPlayingAudioId] = useState<string | null>(null);
  const [audioDurations, setAudioDurations] = useState<Record<string, number>>({});
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [rightClickMenu, setRightClickMenu] = useState<{ x: number; y: number; msgId: string } | null>(null);
  const [showTranscript, setShowTranscript] = useState<Set<string>>(new Set());
  const [voiceMode, setVoiceMode] = useState(false);
  const [showEmojiPicker, setShowEmojiPicker] = useState(false);
  const [activeEmojiCategory, setActiveEmojiCategory] = useState<string>('suggested');
  const [showGifSearch, setShowGifSearch] = useState(false);
  const [gifQuery, setGifQuery] = useState('');
  const [gifResults, setGifResults] = useState<GifResult[]>([]);
  const [isSearchingGifs, setIsSearchingGifs] = useState(false);
  const [savedGifs, setSavedGifs] = useState<SavedGif[]>([]);
  const [showSavedGifs, setShowSavedGifs] = useState(false);
  const [savingGifId, setSavingGifId] = useState<string | null>(null);
  const [isDraggingOver, setIsDraggingOver] = useState(false);
  const [pendingGifs, setPendingGifs] = useState<string[]>([]);
  const [contactContextMenu, setContactContextMenu] = useState<{ x: number; y: number; contactId: string } | null>(null);
  const contactItemRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const [editingContact, setEditingContact] = useState<Contact | null>(null);
  const [userAvatar, _setUserAvatar] = useState<{ avatarUrl?: string; avatar: string }>({ avatar: '我', avatarUrl: undefined });
  const [settingsEditingName, setSettingsEditingName] = useState('');
  const [settingsEditingAvatar, setSettingsEditingAvatar] = useState<string | undefined>(undefined);
  const [isSettingsEditing, setIsSettingsEditing] = useState(false);

  const [configAnthropicKey, setConfigAnthropicKey] = useState('');
  const [configRunninghubKey, setConfigRunninghubKey] = useState('');
  const [configQianwenKey, setConfigQianwenKey] = useState('');
  const [configLoaded, setConfigLoaded] = useState(false);
  const [configSaving, setConfigSaving] = useState(false);
  const [configMessage, setConfigMessage] = useState('');

  // 日记状态
  const [diaryList, setDiaryList] = useState<DiaryMeta[]>([]);
  const [currentDiaryDate, setCurrentDiaryDate] = useState<string>('');
  const [currentDiaryEntry, setCurrentDiaryEntry] = useState<DiaryEntry | null>(null);
  const [isDiaryGenerating, setIsDiaryGenerating] = useState(false);

  // 朋友圈状态
  const [moments, setMoments] = useState<Moment[]>([]);
  const [isMomentsGenerating, setIsMomentsGenerating] = useState(false);

  const currentBgImage = currentContactId ? chatBgImages[currentContactId] : null;

  useEffect(() => {
    if (!configLoaded) {
      api.getConfig().then((data) => {
        if (!data.error) {
          setConfigAnthropicKey(data.anthropic_api_key || '');
          setConfigRunninghubKey(data.runninghub_api_key || '');
          setConfigQianwenKey(data.qianwen_api_key || '');
        }
        setConfigLoaded(true);
      });
    }
  }, [configLoaded]);

  const currentSession = sessions.find(s => s.id === currentSessionId) || null;
  const messages = currentSessionId === 'ai-assistant' ? aiAssistantMessages : (currentSession?.messages || []);
  const currentContact = contacts.find(c => c.id === currentContactId);

  useEffect(() => {
    const loadSessionsFromBackend = async () => {
      try {
        const backendSessions = await api.getSessions();
        const formattedSessions: Session[] = backendSessions.map(s => ({
          id: s.id,
          title: s.title || '新对话',
          messages: s.messages || [],
          createdAt: s.createdAt || Date.now(),
          updatedAt: s.updatedAt || Date.now()
        }));

        const historyResult = await api.getHistory('ai-assistant', 0, 20);
        const formattedHistory: Message[] = historyResult.messages
          .reverse()
          .map((m, idx) => {
            const audioUrl = m.audio_url
              ? (m.audio_url.startsWith('http')
                  ? m.audio_url
                  : `${API_BASE_URL}/api/audio/stream/${m.audio_url.split('/').pop()}`)
              : undefined;
            const imageUrl = m.image_url
              ? (m.image_url.startsWith('http')
                  ? m.image_url
                  : `${API_BASE_URL}${m.image_url}`)
              : undefined;
            return {
              id: `msg_${idx}`,
              role: m.role,
              content: m.content || '',
              imageUrl,
              imageDescription: m.image_description,
              timestamp: new Date(m.timestamp).getTime(),
              audioUrl,
              sticker: m.sticker
            };
          });
        setAiAssistantMessages(formattedHistory);
        setHistoryOffset(historyResult.messages.length);
        setHasMoreHistory(historyResult.has_more);
        shouldScrollInstantRef.current = true;

        if (formattedSessions.length > 0) {
          setSessions(formattedSessions);
        }
      } catch (error) {
        console.error('Failed to load sessions from backend:', error);
        setSessions([]);
      }
    };
    loadSessionsFromBackend();
  }, []);

  useEffect(() => {
    const loadContactsFromBackend = async () => {
      try {
        const response = await api.getContacts();
        if (response.contacts && response.contacts.length > 0) {
          const formattedContacts = response.contacts.map(c => ({
            id: c.id,
            name: c.name,
            avatar: c.avatar || '',
            avatarUrl: c.avatarUrl || (c.avatarUrl ? `${API_BASE_URL}${c.avatarUrl}` : undefined),
            sessionId: c.sessionId
          }));
          setContacts(formattedContacts);
          if (formattedContacts.length > 0 && !formattedContacts.find(c => c.id === currentContactId)) {
            setCurrentContactId(formattedContacts[0].id);
          }
        } else {
          const defaultContact: Contact = {
            id: 'ai-assistant',
            name: 'AI智能助手',
            avatar: '',
            avatarUrl: 'https://api.dicebear.com/7.x/bottts/svg?seed=ai-assistant',
            sessionId: 'ai-assistant'
          };
          setContacts([defaultContact]);
          await api.saveContacts([defaultContact]);
        }
      } catch (error) {
        console.error('Failed to load contacts from backend:', error);
        const defaultContact: Contact = {
          id: 'ai-assistant',
          name: 'AI智能助手',
          avatar: '',
          avatarUrl: 'https://api.dicebear.com/7.x/bottts/svg?seed=ai-assistant',
          sessionId: 'ai-assistant'
        };
        setContacts([defaultContact]);
      }
    };
    loadContactsFromBackend();
  }, []);

  useEffect(() => {
    const loadUserProfileFromBackend = async () => {
      try {
        const response = await api.getUserProfile();
        if (response.profile) {
          _setUserAvatar({
            avatar: response.profile.name || '我',
            avatarUrl: response.profile.avatarUrl ? `${API_BASE_URL}${response.profile.avatarUrl}` : undefined
          });
        }
      } catch (error) {
        console.error('Failed to load user profile from backend:', error);
      }
    };
    loadUserProfileFromBackend();
  }, []);

  useEffect(() => {
    if (isLoadingMore) return;

    if (pendingScrollTopRef.current !== null && chatListRef.current) {
      const chatList = chatListRef.current;
      chatList.scrollTop = chatList.scrollHeight - pendingScrollTopRef.current;
      pendingScrollTopRef.current = null;
      return;
    }

    if (shouldScrollInstantRef.current) {
      chatEndRef.current?.scrollIntoView({ behavior: 'instant' });
      shouldScrollInstantRef.current = false;
      return;
    }

    const chatList = chatListRef.current;
    if (chatList) {
      const isNearBottom = chatList.scrollHeight - chatList.scrollTop - chatList.clientHeight < 200;
      if (isNearBottom) {
        chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }
    }
  }, [messages, isLoadingMore]);

  useEffect(() => {
    if (showEmojiPicker) {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [showEmojiPicker]);

  const handleSearchGifs = async () => {
    if (!gifQuery.trim()) return;
    setIsSearchingGifs(true);
    try {
      const response = await api.searchGifs(gifQuery, 20);
      if (response.error) {
        console.error('GIF search error:', response.error);
        setGifResults([]);
      } else {
        setGifResults(response.results);
      }
    } catch (error) {
      console.error('Failed to search gifs:', error);
      setGifResults([]);
    } finally {
      setIsSearchingGifs(false);
    }
  };

  const handleGifSelect = (gif: GifResult) => {
    setPendingGifs(prev => [...prev, gif.url]);
    setShowGifSearch(false);
    setGifResults([]);
    setGifQuery('');
  };

  const handleBackToEmoji = () => {
    setShowGifSearch(false);
    setShowSavedGifs(false);
    setGifResults([]);
    setGifQuery('');
  };

  const handleSaveGif = async (gif: GifResult) => {
    setSavingGifId(gif.id);
    try {
      const response = await api.saveGif(gif.url, gif.title);
      if (response.success) {
        const savedResponse = await api.getSavedGifs();
        if (!savedResponse.error) {
          setSavedGifs(savedResponse.gifs);
        }
      }
    } catch (error) {
      console.error('Failed to save gif:', error);
    } finally {
      setSavingGifId(null);
    }
  };

  const handleLoadSavedGifs = async () => {
    try {
      const response = await api.getSavedGifs();
      if (!response.error) {
        setSavedGifs(response.gifs);
      }
    } catch (error) {
      console.error('Failed to load saved gifs:', error);
    }
  };

  const handleSelectSavedGif = (savedGif: SavedGif) => {
    setPendingGifs(prev => [...prev, `${API_BASE_URL}${savedGif.url}`]);
    setShowSavedGifs(false);
    setShowGifSearch(false);
  };

  const renderAvatar = (contact: Contact, size: string = 'w-10 h-10', textSize: string = 'text-sm') => {
    if (contact.avatarUrl) {
      return (
        <img
          src={contact.avatarUrl}
          alt={contact.name}
          className={`${size} rounded-xl object-cover flex-shrink-0 avatar-cosmic`}
        />
      );
    }
    const gradients: Record<string, string> = {
      'ai-assistant': 'linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%)',
      'assistant-2':  'linear-gradient(135deg, #4f46e5 0%, #0ea5e9 100%)',
    };
    const gradient = gradients[contact.id] || 'linear-gradient(135deg, #be185d 0%, #7c3aed 100%)';
    return (
      <div
        className={`${size} ${textSize} rounded-xl flex items-center justify-center text-white font-medium flex-shrink-0 avatar-cosmic`}
        style={{ background: gradient }}
      >
        {contact.avatar || contact.name.charAt(0)}
      </div>
    );
  };

  const renderMessageContent = (content: string, imageUrl?: string, imageDescription?: string) => {
    const parts: React.ReactNode[] = [];

    if (imageUrl) {
      parts.push(
        <img
          key="gif"
          src={imageUrl}
          alt={imageDescription || '图片'}
          className="max-w-[120px] max-h-[120px] rounded-lg my-1"
        />
      );
    }

    if (content) {
      parts.push(<span key="text">{content}</span>);
    }

    return parts.length > 0 ? parts : null;
  };

  useEffect(() => {
    if (currentSessionId !== 'ai-assistant') return;

    const chatList = chatListRef.current;
    if (!chatList) return;

    const handleScroll = async () => {
      if (!hasMoreHistory || isLoadingMore) return;

      if (chatList.scrollTop < 100) {
        setIsLoadingMore(true);
        const scrollHeightBefore = chatList.scrollHeight;
        const scrollTopBefore = chatList.scrollTop;

        const historyResult = await api.getHistory('ai-assistant', historyOffset, 20);
        const olderMessages: Message[] = historyResult.messages.reverse().map((m, idx) => {
          const audioUrl = m.audio_url
            ? (m.audio_url.startsWith('http')
                ? m.audio_url
                : `${API_BASE_URL}/api/audio/stream/${m.audio_url.split('/').pop()}`)
            : undefined;
          return {
            id: `msg_${historyOffset + idx}`,
            role: m.role,
            content: m.content,
            timestamp: new Date(m.timestamp).getTime(),
            audioUrl,
            sticker: m.sticker
          };
        });

        if (olderMessages.length > 0) {
          setAiAssistantMessages(prev => [...olderMessages, ...prev]);
          setHistoryOffset(prev => prev + olderMessages.length);
          pendingScrollTopRef.current = scrollHeightBefore - scrollTopBefore;
        }
        setHasMoreHistory(historyResult.has_more);
        setIsLoadingMore(false);
      }
    };

    chatList.addEventListener('scroll', handleScroll);
    return () => chatList.removeEventListener('scroll', handleScroll);
  }, [currentSessionId, hasMoreHistory, isLoadingMore, historyOffset]);

  useEffect(() => {
    if (activeNav === 'chat') {
      setCurrentSessionId('ai-assistant');
      setTimeout(() => {
        chatEndRef.current?.scrollIntoView({ behavior: 'instant' });
      }, 100);
    }
  }, [activeNav]);

  useEffect(() => {
    const preloadAudioDuration = (msg: Message) => {
      if (!msg.audioUrl || !msg.id || audioDurations[msg.id]) return;
      const msgId = msg.id;
      const audio = new Audio();
      audio.addEventListener('loadedmetadata', () => {
        setAudioDurations(prev => ({
          ...prev,
          [msgId]: Math.ceil(audio.duration)
        }));
      });
      audio.src = msg.audioUrl;
    };

    messages.forEach(preloadAudioDuration);
  }, [messages, audioDurations]);

  useEffect(() => {
    if (showChatMenu) {
      const timer = setTimeout(() => {
        setShowChatMenu(false);
      }, 3000);
      return () => clearTimeout(timer);
    }
  }, [showChatMenu]);

  useEffect(() => {
    const handleClick = () => {
      if (contactContextMenu) {
        setContactContextMenu(null);
      }
    };
    if (contactContextMenu) {
      document.addEventListener('click', handleClick);
      return () => document.removeEventListener('click', handleClick);
    }
  }, [contactContextMenu]);

  useEffect(() => {
    window.electronAPI?.onMenuAction((action: string) => {
      switch (action) {
        case 'save-chat':
          handleSaveChat();
          break;
        case 'export-chat':
          handleExportChat();
          break;
        case 'clear-chat':
          handleClearChat();
          break;
        case 'about':
          handleShowAbout();
          break;
        case 'help':
          handleShowHelp();
          break;
      }
    });
  }, []);

  useEffect(() => {
    const loadBackgroundImage = async () => {
      try {
        if (window.electronAPI?.loadBackgroundImage) {
          const result = await window.electronAPI.loadBackgroundImage();
          if (result?.success && result.content) {
            const images = JSON.parse(result.content);
            setChatBgImages(images);
          }
        } else {
          const saved = localStorage.getItem('chatBgImages');
          if (saved) {
            setChatBgImages(JSON.parse(saved));
          }
        }
      } catch (error) {
        console.error('Failed to load background image:', error);
      }
    };
    loadBackgroundImage();
  }, []);

  useEffect(() => {
    if (activeNav === 'diary') {
      api.getDiaryList().then(res => {
        if (!res.error) setDiaryList(res.entries);
        if (!res.error && res.entries.length > 0 && !currentDiaryDate) {
          const latest = res.entries[0].date;
          setCurrentDiaryDate(latest);
          api.getDiaryEntry(latest).then(r => { if (r.entry) setCurrentDiaryEntry(r.entry); });
        }
      });
    }
    if (activeNav === 'moments') {
      api.getMoments(0, 30).then(res => { if (!res.error) setMoments(res.moments); });
    }
  }, [activeNav]);

  const handleSelectDiaryDate = async (date: string) => {
    setCurrentDiaryDate(date);
    setCurrentDiaryEntry(null);
    const res = await api.getDiaryEntry(date);
    if (res.entry) setCurrentDiaryEntry(res.entry);
  };

  const handleGenerateDiary = async () => {
    setIsDiaryGenerating(true);
    const today = new Date().toISOString().slice(0, 10);
    try {
      const res = await api.generateDiary(today);
      if (res.entry) {
        setCurrentDiaryEntry(res.entry);
        setCurrentDiaryDate(today);
        const listRes = await api.getDiaryList();
        if (!listRes.error) setDiaryList(listRes.entries);
      }
    } finally {
      setIsDiaryGenerating(false);
    }
  };

  const handleGenerateMoment = async () => {
    setIsMomentsGenerating(true);
    try {
      const res = await api.generateMoment();
      if (res.moment) setMoments(prev => [res.moment!, ...prev]);
    } finally {
      setIsMomentsGenerating(false);
    }
  };

  const stageLabel = (stage: string) => {
    const map: Record<string, string> = {
      S1_ACQUAINTANCE: '陌生期', S2_FAMILIAR: '熟悉期',
      S3_FLIRTATIOUS: '暧昧期', S4_HEARTBEAT: '心动期', S5_BELONGING: '归属期',
    };
    return map[stage] || stage;
  };

  const handleSaveChat = () => {
    if (!currentSession) return;
    const content = JSON.stringify(currentSession, null, 2);
    const blob = new Blob([content], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chat-${currentSession.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportChat = () => {
    if (!currentSession) return;
    const content = currentSession.messages.map(m => 
      `${m.role === 'user' ? '用户' : '助手'}: ${m.content}`
    ).join('\n\n');
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chat-${currentSession.id}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleClearChat = () => {
    if (!currentSession) return;
    setSessions(sessions.map(s => 
      s.id === currentSession.id 
        ? { ...s, messages: [], updatedAt: Date.now() }
        : s
    ));
  };

  const handleShowAbout = () => {
    alert('AI Agent 助手 v1.0.0\n\n基于 React + Tailwind CSS + Electron 构建');
  };

  const handleShowHelp = () => {
    alert('使用说明：\n\n1. 选择联系人：在通讯录中选择联系人\n2. 发送消息：在输入框输入内容\n3. 与联系人对话');
  };

  const handlePlayAudio = (msg: Message) => {
    if (!msg.audioUrl || !msg.id) return;
    const msgId = msg.id;

    if (playingAudioId === msgId) {
      audioRef.current?.pause();
      setPlayingAudioId(null);
    } else {
      if (!audioRef.current) {
        audioRef.current = new Audio();
        audioRef.current.addEventListener('ended', () => setPlayingAudioId(null));
        audioRef.current.addEventListener('loadedmetadata', () => {
          if (audioRef.current) {
            setAudioDurations(prev => ({
              ...prev,
              [msgId]: Math.ceil(audioRef.current!.duration)
            }));
          }
        });
      }
      audioRef.current.src = msg.audioUrl;
      audioRef.current.play();
      setPlayingAudioId(msgId);
    }
  };

  const formatDuration = (seconds: number): string => {
    if (!seconds || isNaN(seconds)) return '0"';
    return `${Math.ceil(seconds)}"`;
  };

  const handleRightClick = (e: React.MouseEvent, msg: Message) => {
    if (!msg.audioUrl || !msg.id) return;
    e.preventDefault();
    e.stopPropagation();
    const target = e.currentTarget as HTMLElement;
    const rect = target.getBoundingClientRect();
    setRightClickMenu({ x: rect.right + 8, y: rect.top + rect.height / 2 - 20, msgId: msg.id });
  };

  const handleShowTranscript = () => {
    if (!rightClickMenu) return;
    const newShow = new Set(showTranscript);
    newShow.add(rightClickMenu.msgId);
    setShowTranscript(newShow);
    setRightClickMenu(null);
  };

  useEffect(() => {
    const handleClickOutside = () => {
      setRightClickMenu(null);
      setShowEmojiPicker(false);
    };
    document.addEventListener('click', handleClickOutside);
    return () => document.removeEventListener('click', handleClickOutside);
  }, []);

  const handleSendMessage = async () => {
    if (!inputValue.trim() && pendingGifs.length === 0) return;

    const content = inputValue.trim();
    const imageUrl = pendingGifs.length > 0 ? pendingGifs[pendingGifs.length - 1] : undefined;

    const userMessage: Message = {
      role: 'user',
      content,
      imageUrl,
      timestamp: Date.now()
    };

    shouldScrollInstantRef.current = true;
    if (currentSessionId === 'ai-assistant') {
      setAiAssistantMessages(prev => [...prev, userMessage]);
    } else if (currentSession) {
      setSessions(sessions.map(s =>
        s.id === currentSession.id
          ? { ...s, messages: [...s.messages, userMessage], updatedAt: Date.now() }
          : s
      ));
    }

    setInputValue('');
    setPendingGifs([]);
    setIsTyping(true);

    try {
      const sessionId = currentSessionId === 'ai-assistant' ? 'ai-assistant' : currentSession?.id;
      if (!sessionId) return;

      const assistantMessage = await api.sendMessage(inputValue.trim(), sessionId, voiceMode, imageUrl);

      shouldScrollInstantRef.current = true;
      if (currentSessionId === 'ai-assistant') {
        setAiAssistantMessages(prev => [...prev, assistantMessage]);
      } else if (currentSession) {
        setSessions(prev => prev.map(s =>
          s.id === currentSession.id
            ? { ...s, messages: [...s.messages, assistantMessage], updatedAt: Date.now() }
            : s
        ));
      }
    } catch (error) {
      console.error('Chat error:', error);
      const errorMessage: Message = {
        role: 'assistant',
        content: `错误: ${error instanceof Error ? error.message : '未知错误'}`,
        timestamp: Date.now()
      };

      shouldScrollInstantRef.current = true;
      if (currentSessionId === 'ai-assistant') {
        setAiAssistantMessages(prev => [...prev, errorMessage]);
      } else if (currentSession) {
        setSessions(prev => prev.map(s =>
          s.id === currentSession.id
            ? { ...s, messages: [...s.messages, errorMessage], updatedAt: Date.now() }
            : s
        ));
      }
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <div className="flex h-screen bg-[#06091f] overflow-hidden">
      {showSidebar && (
        <>
      {/* 微信风格左侧导航栏 */}
      <div className="w-[60px] min-w-[60px] flex flex-col items-center py-3 justify-between h-full cosmic-sidebar-bg" style={{ borderRight: '1px solid rgba(100,119,255,0.2)' }}>
        {/* 顶部所有按钮 - 头像、聊天、通讯录、发现 */}
        <div className="flex flex-col items-center">
          {/* 用户头像 */}
          <button
            onClick={() => setActiveNav('settings')}
            className="w-10 h-10 rounded-xl overflow-hidden flex items-center justify-center mb-2 hover:opacity-80 transition-opacity"
          >
            {userAvatar.avatarUrl ? (
              <img src={userAvatar.avatarUrl} alt={userAvatar.avatar} className="w-full h-full object-cover" />
            ) : (
              <div className="w-full h-full flex items-center justify-center text-[#c4b5fd] text-sm font-medium"
                style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)' }}>
                {userAvatar.avatar}
              </div>
            )}
          </button>
          
          {/* 聊天 */}
          <button 
            onClick={() => setActiveNav('chat')}
            className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 hover:bg-[#141c40] transition-all ${activeNav === 'chat' ? 'text-[#a78bfa] nav-icon-active' : 'text-[#4a5580]'}`}
            title="聊天"
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
            </svg>
          </button>
          
          {/* 通讯录 */}
          <button 
            onClick={() => setActiveNav('contacts')}
            className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 hover:bg-[#141c40] transition-all ${activeNav === 'contacts' ? 'text-[#a78bfa] nav-icon-active' : 'text-[#4a5580]'}`}
            title="通讯录"
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
              <circle cx="9" cy="7" r="4"></circle>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
              <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
            </svg>
          </button>
          
          {/* 发现 */}
          <button
            onClick={() => setActiveNav('discover')}
            className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 hover:bg-[#141c40] transition-all ${activeNav === 'discover' ? 'text-[#a78bfa] nav-icon-active' : 'text-[#4a5580]'}`}
            title="发现"
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon>
            </svg>
          </button>

          {/* 日记 */}
          <button
            onClick={() => setActiveNav('diary')}
            className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 hover:bg-[#141c40] transition-all ${activeNav === 'diary' ? 'text-[#a78bfa] nav-icon-active' : 'text-[#4a5580]'}`}
            title="日记"
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path>
              <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path>
            </svg>
          </button>

          {/* 朋友圈 */}
          <button
            onClick={() => setActiveNav('moments')}
            className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 hover:bg-[#141c40] transition-all ${activeNav === 'moments' ? 'text-[#a78bfa] nav-icon-active' : 'text-[#4a5580]'}`}
            title="朋友圈"
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <circle cx="12" cy="12" r="3"></circle>
              <line x1="12" y1="2" x2="12" y2="5"></line>
              <line x1="12" y1="19" x2="12" y2="22"></line>
              <line x1="2" y1="12" x2="5" y2="12"></line>
              <line x1="19" y1="12" x2="22" y2="12"></line>
            </svg>
          </button>
        </div>
        
        {/* 底部设置按钮 */}
        <button 
          onClick={() => setActiveNav('settings')}
          className="w-10 h-10 rounded-lg flex items-center justify-center hover:bg-[#141c40] text-[#4a5580] hover:text-[#a78bfa] transition-all"
          title="设置"
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="3"></circle>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
          </svg>
        </button>
      </div>

      {/* 左侧边栏 - 根据导航项显示不同内容 */}
      <div className="w-[240px] min-w-[240px] flex-shrink-0 flex flex-col cosmic-sidebar-bg" style={{ borderRight: '1px solid rgba(100,119,255,0.15)' }}>
        {activeNav === 'chat' && (
          <>
            {/* 搜索框 */}
            <div className="px-3 py-3 bg-[#0a0f2e]">
              <div className="flex items-center bg-[#141c40] rounded px-3 py-2" style={{ border: '1px solid rgba(100,119,255,0.15)' }}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#4a5580" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="mr-2">
                  <circle cx="11" cy="11" r="8"></circle>
                  <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
                </svg>
                <span className="bg-transparent text-sm text-[#4a5580] flex-1">搜索</span>
              </div>
            </div>

            {/* 联系人列表 */}
            <div className="flex-1 overflow-y-auto relative">
              {contacts.map((contact) => (
                <div
                  ref={(el) => { contactItemRefs.current[contact.id] = el; }}
                  key={contact.id}
                  onClick={() => {
                    setCurrentContactId(contact.id);
                    setCurrentSessionId(contact.sessionId);
                    setActiveNav('chat');
                  }}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    const rect = e.currentTarget.getBoundingClientRect();
                    setContactContextMenu({ x: rect.left, y: rect.bottom + 4, contactId: contact.id });
                  }}
                  className={`flex items-center px-4 py-3 cursor-pointer transition-all border-b border-[#1e2d5a]/25 ${
                    currentContactId === contact.id
                      ? 'contact-item-active'
                      : 'hover:bg-[#141c40]'
                  }`}
                >
                  {renderAvatar(contact)}
                  <div className="ml-3 flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[#e8eeff] text-sm font-medium truncate flex-1 mr-2">
                        {contact.name}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
              {contactContextMenu && (
                <div
                  className="w-[200px] bg-[#0d1230] rounded-lg p-1 z-50 border border-[rgba(100,119,255,0.3)]"
                  style={{ position: 'absolute', left: '20px', top: '70px' }}
                >
                  <button
                    onClick={() => {
                      const contact = contacts.find(c => c.id === contactContextMenu.contactId);
                      if (contact) {
                        setEditingContact(contact);
                      }
                      setContactContextMenu(null);
                    }}
                    className="w-full px-4 py-2 text-left text-sm text-white hover:bg-[#141c40] rounded-lg transition-colors"
                  >
                    修改头像和名称
                  </button>
                </div>
              )}
            </div>
          </>
        )}

        {activeNav === 'contacts' && (
          <>
            {/* 通讯录标题 */}
            <div className="h-[50px] flex items-center px-4 border-b border-[#1e2d5a] cosmic-header">
              <span className="text-[#c4b5fd] text-sm font-medium">通讯录</span>
            </div>
            
            {/* 通讯录列表 */}
            <div className="flex-1 overflow-y-auto">
              {contacts.map((contact) => (
                <div
                  ref={(el) => { contactItemRefs.current[`contacts-${contact.id}`] = el; }}
                  key={contact.id}
                  onClick={() => {
                    setCurrentContactId(contact.id);
                    setCurrentSessionId(contact.sessionId);
                    setActiveNav('chat');
                  }}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    const rect = e.currentTarget.getBoundingClientRect();
                    setContactContextMenu({ x: rect.left, y: rect.bottom + 4, contactId: contact.id });
                  }}
                  className="px-4 py-3 border-b border-[#1e2d5a]/25 hover:bg-[#141c40] cursor-pointer transition-colors"
                >
                  <div className="flex items-center">
                    {renderAvatar(contact)}
                    <div className="ml-3 flex-1">
                      <span className="text-[#e8eeff] text-sm">{contact.name}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {activeNav === 'discover' && (
          <>
            {/* 发现标题 */}
            <div className="h-[50px] flex items-center px-4 border-b border-[#1e2d5a] cosmic-header">
              <span className="text-[#c4b5fd] text-sm font-medium">发现</span>
            </div>
            
            {/* 发现内容 */}
            <div className="flex-1 overflow-y-auto p-4">
              <div className="text-center text-[#5a6899] text-sm py-20">
                暂无内容
              </div>
            </div>
          </>
        )}

        {activeNav === 'me' && (
          <>
            {/* 我的标题 */}
            <div className="h-[50px] flex items-center px-4 border-b border-[#1e2d5a] cosmic-header">
              <span className="text-[#c4b5fd] text-sm font-medium">我</span>
            </div>

            {/* 我的内容 */}
            <div className="flex-1 overflow-y-auto p-4">
              <div className="flex flex-col items-center">
                <div className="w-20 h-20 rounded-xl flex items-center justify-center text-white text-2xl font-medium mb-4 avatar-cosmic"
                  style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)' }}>
                  我
                </div>
                <span className="text-[#e8eeff] text-base font-medium">用户名</span>
              </div>
            </div>
          </>
        )}

        {activeNav === 'diary' && (
          <>
            <div className="h-[50px] flex items-center px-4 border-b border-[#1e2d5a] cosmic-header">
              <span className="text-[#c4b5fd] text-sm font-medium">日记</span>
            </div>
            <div className="flex-1 overflow-y-auto">
              {diaryList.length === 0 ? (
                <div className="text-center text-[#4a5580] text-xs py-10 px-4">暂无日记<br/>点击「生成今日日记」开始</div>
              ) : (
                diaryList.map(item => (
                  <div
                    key={item.date}
                    onClick={() => handleSelectDiaryDate(item.date)}
                    className={`px-4 py-3 cursor-pointer border-b border-[#1e2d5a]/30 transition-all ${
                      currentDiaryDate === item.date ? 'contact-item-active' : 'hover:bg-[#141c40]'
                    }`}
                  >
                    <div className="text-sm text-[#e8eeff]">{item.date}</div>
                    {item.stage && <div className="text-xs text-[#7c3aed] mt-0.5">{stageLabel(item.stage)}</div>}
                  </div>
                ))
              )}
            </div>
          </>
        )}

        {activeNav === 'moments' && (
          <>
            <div className="h-[50px] flex items-center px-4 border-b border-[#1e2d5a] cosmic-header">
              <span className="text-[#c4b5fd] text-sm font-medium">朋友圈</span>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <div className="text-xs text-[#4a5580] text-center py-4">
                {moments.length > 0 ? `共 ${moments.length} 条动态` : '暂无动态'}
              </div>
            </div>
          </>
        )}
      </div>
      </>
      )}

      {/* 右侧内容区域 */}
      <div className="flex-1 flex flex-col min-w-0 bg-[#06091f]">
        {activeNav === 'chat' && (
          <>
            {/* 微信风格聊天头部 */}
            <div className="h-[60px] flex items-center justify-between px-6 border-b border-[#1e2d5a] flex-shrink-0 cosmic-header">
              <button
                onClick={() => setShowSidebar(!showSidebar)}
                className="p-2 rounded hover:bg-[#141c40] text-[#5a6899] hover:text-[#8892c0] transition-colors"
                title="收起侧边栏"
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="3" y1="12" x2="21" y2="12"></line>
                  <line x1="3" y1="6" x2="21" y2="6"></line>
                  <line x1="3" y1="18" x2="21" y2="18"></line>
                </svg>
              </button>
              <h2 className="text-base font-medium text-[#e8eeff]">
                {isTyping ? (
                  <span className="flex items-center gap-1">
                    <span className="cosmic-typing">正在输入中</span>
                    <span className="animate-bounce">.</span>
                    <span className="animate-bounce" style={{animationDelay: '150ms'}}>.</span>
                    <span className="animate-bounce" style={{animationDelay: '300ms'}}>.</span>
                  </span>
                ) : (
                  contacts.find(c => c.id === currentContactId)?.name || 'AI智能助手'
                )}
              </h2>
              <div className="relative w-20 flex justify-end">
                <button
                  onClick={() => setShowChatMenu(!showChatMenu)}
                  className="p-2 rounded hover:bg-[#141c40] text-[#5a6899] hover:text-[#8892c0] transition-colors"
                >
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                    <circle cx="12" cy="5" r="2"></circle>
                    <circle cx="12" cy="12" r="2"></circle>
                    <circle cx="12" cy="19" r="2"></circle>
                  </svg>
                </button>
                
                {showChatMenu && (
                  <div className="absolute top-full right-0 mt-1 w-48 bg-[#0d1230] rounded-lg shadow-lg border border-[#1e2d5a] z-50">
                    <button
                      onClick={() => {
                        backgroundInputRef.current?.click();
                        setShowChatMenu(false);
                      }}
                      className="w-full px-4 py-3 text-left text-sm text-[#e8eeff] hover:bg-[#141c40] transition-colors flex items-center gap-3"
                    >
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                        <circle cx="8.5" cy="8.5" r="1.5"></circle>
                        <polyline points="21 15 16 10 5 21"></polyline>
                      </svg>
                      设置聊天背景
                    </button>
                  </div>
                )}
              </div>
            </div>
            
            <input
              type="file"
              ref={backgroundInputRef}
              className="hidden"
              accept="image/*"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file && currentContactId) {
                  const reader = new FileReader();
                  reader.onload = async (event) => {
                    const base64Data = event.target?.result as string;
                    const newImages = { ...chatBgImages, [currentContactId]: base64Data };
                    setChatBgImages(newImages);
                    try {
                      if (window.electronAPI?.saveBackgroundImage) {
                        await window.electronAPI.saveBackgroundImage(JSON.stringify(newImages));
                      } else {
                        localStorage.setItem('chatBgImages', JSON.stringify(newImages));
                      }
                    } catch (error) {
                      console.error('Failed to save background image:', error);
                    }
                  };
                  reader.readAsDataURL(file);
                }
                if (e.target) e.target.value = '';
              }}
            />

            {/* 微信风格消息列表 */}
            <div
              ref={chatListRef}
              className="flex-1 overflow-y-auto p-4 cosmic-chat-bg"
              style={currentBgImage ? {
                backgroundImage: `url(${currentBgImage})`,
                backgroundSize: 'cover',
                backgroundPosition: 'center'
              } : {}}
            >
              {isLoadingMore && (
                <div className="text-center py-3 text-[#a78bfa] text-sm sticky top-0 z-10 cosmic-typing" style={{ background: 'rgba(10,15,46,0.9)', borderBottom: '1px solid rgba(100,119,255,0.2)', backdropFilter: 'blur(8px)' }}>
                  ⬆ 加载历史消息中...
                </div>
              )}
              {messages.map((msg, i) => (
                <div key={i}>
                  <div className={`mb-4 flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    {msg.role === 'assistant' && currentContact && (
                      <div className="mr-2">
                        {renderAvatar(currentContact, 'w-8 h-8', 'text-xs')}
                      </div>
                    )}

                    <div
                      className={`relative px-3 rounded-lg text-sm leading-relaxed max-w-[75%] min-h-8 flex items-center ${
                        msg.role === 'user'
                          ? 'user-msg-bubble'
                          : 'ai-msg-bubble'
                      }`}
                    >
                      {msg.role === 'user' ? (
                        <div className="absolute right-[-6px] top-3 w-0 h-0 border-t-8 border-t-transparent border-l-8 border-l-[#5b21b6] border-b-8 border-b-transparent"></div>
                      ) : (
                        <div className="absolute left-[-6px] top-3 w-0 h-0 border-t-8 border-t-transparent border-r-8 border-r-[#141c40] border-b-8 border-b-transparent"></div>
                      )}
                      {msg.audioUrl ? (
                        <div
                          className={`flex items-center gap-2 min-w-[120px] cursor-pointer ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
                          onClick={() => handlePlayAudio(msg)}
                          onContextMenu={(e) => handleRightClick(e, msg)}
                        >
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                            playingAudioId === msg.id ? 'bg-[#7c3aed]' : 'bg-[#7c3aed]/70'
                          }`}>
                            {playingAudioId === msg.id ? (
                              <svg width="16" height="16" viewBox="0 0 24 24" fill="white">
                                <rect x="6" y="4" width="4" height="16"></rect>
                                <rect x="14" y="4" width="4" height="16"></rect>
                              </svg>
                            ) : (
                              <svg width="16" height="16" viewBox="0 0 24 24" fill="white">
                                <polygon points="5 3 19 12 5 21 5 3"></polygon>
                              </svg>
                            )}
                          </div>
                          <div className="flex-1 flex items-center gap-1">
                            <div className={`flex items-center gap-[2px] ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                              {[...Array(5)].map((_, idx) => (
                                <div
                                  key={idx}
                                  className={`w-1 rounded-full transition-all ${playingAudioId === msg.id ? 'bg-[#a78bfa] animate-pulse' : 'bg-[#2a3870]'}`}
                                  style={{
                                    height: `${8 + Math.random() * 12}px`,
                                    animationDelay: `${idx * 100}ms`
                                  }}
                                ></div>
                              ))}
                            </div>
                            <span className="text-xs text-[#8892c0] ml-1">
                              {msg.id && audioDurations[msg.id] ? formatDuration(audioDurations[msg.id]) : '加载中...'}
                            </span>
                          </div>
                        </div>
                      ) : msg.content || msg.imageUrl ? (
                        msg.role === 'assistant' ? (
                          <div className="text-sm leading-relaxed">
                            <ReactMarkdown>{msg.content}</ReactMarkdown>
                            {msg.sticker && (
                              <img
                                key="sticker"
                                src={`${API_BASE_URL}${msg.sticker}`}
                                alt="sticker"
                                className="max-w-[120px] max-h-[120px] rounded-lg my-1"
                              />
                            )}
                          </div>
                        ) : (
                          <div className="text-sm whitespace-pre-wrap">
                            {renderMessageContent(msg.content, msg.imageUrl, msg.imageDescription)}
                          </div>
                        )
                      ) : null}
                    </div>

                    {msg.role === 'user' && (
                      <div className="ml-2">
                        {userAvatar.avatarUrl ? (
                          <img src={userAvatar.avatarUrl} alt="我" className="w-8 h-8 rounded-xl object-cover flex-shrink-0" />
                        ) : (
                          <div className="w-8 h-8 rounded-xl flex items-center justify-center text-white text-xs font-medium flex-shrink-0 avatar-cosmic"
                            style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)' }}>
                            {userAvatar.avatar}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  {msg.id && showTranscript.has(msg.id) && (
                    <div className={`mb-4 flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                      {msg.role === 'assistant' && (
                        <div className="w-8 mr-2"></div>
                      )}
                      <div
                        className={`relative px-3 py-2 rounded-lg text-sm leading-relaxed max-w-[75%] ${
                          msg.role === 'user'
                            ? 'user-msg-bubble'
                            : 'ai-msg-bubble'
                        }`}
                      >
                        {msg.role === 'user' ? (
                          <div className="absolute right-[-6px] top-3 w-0 h-0 border-t-8 border-t-transparent border-l-8 border-l-[#5b21b6] border-b-8 border-b-transparent"></div>
                        ) : (
                          <div className="absolute left-[-6px] top-3 w-0 h-0 border-t-8 border-t-transparent border-r-8 border-r-[#141c40] border-b-8 border-b-transparent"></div>
                        )}
                        {msg.role === 'assistant' ? (
                          <div className="text-sm leading-relaxed">
                            <ReactMarkdown>{msg.content}</ReactMarkdown>
                          </div>
                        ) : (
                          <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              ))}

              {rightClickMenu && (
                <div
                  className="fixed bg-[#0d1230] rounded-lg p-2 z-50"
                  style={{ width: '150px', height: '40px', left: '50px', top: '0px', border: '1px solid rgba(100,119,255,0.3)', boxShadow: '0 8px 32px rgba(0,0,0,0.6), 0 0 20px rgba(124,58,237,0.12)', backdropFilter: 'blur(12px)' }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <button
                    onClick={handleShowTranscript}
                    className="px-4 text-left text-sm text-white hover:bg-[#141c40] rounded-lg transition-colors flex items-center gap-2"
                    style={{ width: '130px', height: '20px' }}
                  >
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M14.017 21v-7.391c0-5.704 3.731-9.57 8.983-10.609l.995 2.151c-2.432.917-3.995 3.638-3.995 5.849h4v10h-9.983z"></path>
                      <path d="M1.994 21v-7.391c0-5.704 3.748-9.57 9.006-10.609l.996 2.151c-2.433.917-3.996 3.638-3.996 5.849h3.983v10h-9.983z"></path>
                    </svg>
                    <span>语音转文字</span>
                  </button>
                </div>
              )}

              {showEmojiPicker && (
                <div className="sticky bottom-0 z-40 rounded-t-lg" style={{ background: 'rgba(10,15,46,0.98)', borderTop: '1px solid rgba(100,119,255,0.2)', backdropFilter: 'blur(16px)' }} onClick={(e) => e.stopPropagation()}>
                  <div className="max-h-[360px] overflow-y-auto">
                    {showGifSearch ? (
                      <div className="p-3">
                        <div className="flex items-center gap-2 mb-3">
                          <button 
                            onClick={handleBackToEmoji}
                            className="w-10 h-10 flex items-center justify-center text-[#5a6899] hover:text-[#8892c0] hover:bg-[#141c40] rounded-lg transition-colors"
                            title="返回"
                          >
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <polyline points="15 18 9 12 15 6"></polyline>
                            </svg>
                          </button>
                          <input
                            type="text"
                            value={gifQuery}
                            onChange={(e) => setGifQuery(e.target.value)}
                            onKeyDown={(e) => e.key === 'Enter' && handleSearchGifs()}
                            placeholder="搜索网络表情包..."
                            className="flex-1 px-3 py-2 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] placeholder:text-[#3a4578]"
                          />
                          <button 
                            onClick={handleSearchGifs}
                            disabled={isSearchingGifs}
                            className="px-4 py-2 neon-send-btn rounded-lg transition-all disabled:opacity-50"
                          >
                            {isSearchingGifs ? '搜索中...' : '搜索'}
                          </button>
                        </div>
                        {gifResults.length > 0 ? (
                          <div className="grid grid-cols-3 gap-2">
                            {gifResults.map((gif) => (
                              <div key={gif.id} className="relative group">
                                <button
                                  onClick={() => handleGifSelect(gif)}
                                  className="w-full overflow-hidden rounded-lg hover:opacity-80 transition-opacity"
                                >
                                  <img 
                                    src={gif.preview} 
                                    alt={gif.title}
                                    className="w-full h-auto object-cover"
                                    loading="lazy"
                                  />
                                </button>
                                <button
                                  onClick={() => handleSaveGif(gif)}
                                  disabled={savingGifId === gif.id}
                                  className="absolute top-1 right-1 w-7 h-7 flex items-center justify-center bg-black/50 hover:bg-black/70 rounded-full opacity-0 group-hover:opacity-100 transition-opacity"
                                  title="收藏"
                                >
                                  {savingGifId === gif.id ? (
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" className="animate-spin">
                                      <circle cx="12" cy="12" r="10" strokeOpacity="0.3"></circle>
                                      <path d="M12 2a10 10 0 0 1 10 10" strokeLinecap="round"></path>
                                    </svg>
                                  ) : (
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                      <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                                    </svg>
                                  )}
                                </button>
                              </div>
                            ))}
                          </div>
                        ) : gifQuery && !isSearchingGifs ? (
                          <div className="text-center text-[#5a6899] py-8">
                            未找到表情包
                          </div>
                        ) : null}
                      </div>
                    ) : showSavedGifs ? (
                      <div className="p-3">
                        <div className="flex items-center gap-2 mb-3">
                          <button 
                            onClick={handleBackToEmoji}
                            className="w-10 h-10 flex items-center justify-center text-[#5a6899] hover:text-[#8892c0] hover:bg-[#141c40] rounded-lg transition-colors"
                            title="返回"
                          >
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <polyline points="15 18 9 12 15 6"></polyline>
                            </svg>
                          </button>
                          <span className="flex-1 text-center font-medium text-[#e8eeff]">我的收藏</span>
                          <button 
                            onClick={() => {
                              const input = window.document.createElement('input');
                              input.type = 'file';
                              input.accept = 'image/*';
                              input.multiple = true;
                              input.onchange = async (e) => {
                                const files = (e.target as HTMLInputElement).files;
                                if (files) {
                                  for (const file of files) {
                                    const reader = new FileReader();
                                    reader.onload = async (event) => {
                                      const base64 = event.target?.result as string;
                                      await api.uploadLocalEmoji(base64, file.name);
                                    };
                                    reader.readAsDataURL(file);
                                  }
                                  await handleLoadSavedGifs();
                                }
                              };
                              input.click();
                            }}
                            className="w-10 h-10 flex items-center justify-center text-[#a78bfa] hover:text-[#c4b5fd] hover:bg-[#141c40] rounded-lg transition-colors"
                            title="从本地导入"
                          >
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                              <polyline points="17 8 12 3 7 8"></polyline>
                              <line x1="12" y1="3" x2="12" y2="15"></line>
                            </svg>
                          </button>
                        </div>
                        {savedGifs.length > 0 ? (
                          <div className="flex flex-wrap gap-2">
                            {savedGifs.map((gif) => (
                              <button
                                key={gif.id}
                                onClick={() => handleSelectSavedGif(gif)}
                                className="overflow-hidden rounded-lg hover:opacity-80 transition-opacity w-[48px] h-[48px] flex items-center justify-center p-0"
                              >
                                <img 
                                  src={`${API_BASE_URL}${gif.url}`}
                                  alt={gif.title}
                                  className="w-full h-full object-cover"
                                  loading="lazy"
                                />
                              </button>
                            ))}
                          </div>
                        ) : (
                          <div className="text-center text-[#5a6899] py-8">
                            暂无收藏的表情包
                          </div>
                        )}
                      </div>
                    ) : (
                      <EmojiPicker
                        key={activeEmojiCategory}
                        onEmojiClick={(emojiData: EmojiClickData) => {
                          setInputValue(prev => prev + emojiData.emoji);
                        }}
                        style={{
                          width: '100%',
                          borderRadius: '0',
                          border: 'none',
                          boxShadow: 'none',
                          backgroundColor: '#0a0f2e',
                          maxHeight: '360px',
                        }}
                        searchDisabled={true}
                        previewConfig={{
                          showPreview: false,
                        }}
                        theme={Theme.DARK}
                        categories={activeEmojiCategory === 'suggested' 
                          ? [{ category: Categories.SUGGESTED, name: '最近使用' }]
                          : [{ category: Categories.SMILEYS_PEOPLE, name: '表情' }]
                        }
                        skinTonesDisabled={true}
                      />
                    )}
                  </div>
                  <div className="flex items-center gap-2 px-3 py-2 border-t border-[#1e2d5a]">
                    <button 
                      onClick={() => {
                        setShowGifSearch(true);
                        setShowSavedGifs(false);
                        setGifQuery('');
                        setGifResults([]);
                      }}
                      className={`w-10 h-10 flex items-center justify-center hover:bg-[#141c40] rounded-lg transition-colors ${showGifSearch ? 'text-[#a78bfa]' : 'text-[#5a6899] hover:text-[#8892c0]'}`}
                      title="搜索"
                    >
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="11" cy="11" r="8"></circle>
                        <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
                      </svg>
                    </button>
                    <button 
                      className={`w-10 h-10 flex items-center justify-center hover:bg-[#141c40] rounded-lg transition-colors ${activeEmojiCategory === 'suggested' ? 'text-[#a78bfa]' : 'text-[#5a6899] hover:text-[#a78bfa]'}`}
                      title="最近使用"
                      onClick={() => {
                        setActiveEmojiCategory('suggested');
                        setShowGifSearch(false);
                        setShowSavedGifs(false);
                      }}
                    >
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="12" r="10"></circle>
                        <path d="M12 6v6l4 2"></path>
                      </svg>
                    </button>
                    <button 
                      className={`w-10 h-10 flex items-center justify-center hover:bg-[#141c40] rounded-lg transition-colors ${activeEmojiCategory === 'smileys_people' ? 'text-[#a78bfa]' : 'text-[#5a6899] hover:text-[#a78bfa]'}`}
                      title="表情"
                      onClick={() => {
                        setActiveEmojiCategory('smileys_people');
                        setShowGifSearch(false);
                        setShowSavedGifs(false);
                      }}
                    >
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="12" r="10"></circle>
                        <path d="M8 14s1.5 2 4 2 4-2 4-2"></path>
                        <line x1="9" y1="9" x2="9.01" y2="9"></line>
                        <line x1="15" y1="9" x2="15.01" y2="9"></line>
                      </svg>
                    </button>
                    <button 
                      onClick={() => {
                        handleLoadSavedGifs();
                        setShowSavedGifs(true);
                        setShowGifSearch(false);
                      }}
                      className={`w-10 h-10 flex items-center justify-center hover:bg-[#141c40] rounded-lg transition-colors ${showSavedGifs ? 'text-[#f472b6]' : 'text-[#5a6899] hover:text-[#f472b6]'}`}
                      title="收藏"
                    >
                      <svg width="22" height="22" viewBox="0 0 24 24" fill={showSavedGifs ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                      </svg>
                    </button>
                  </div>
                </div>
              )}

              <div ref={chatEndRef} />
            </div>

            {/* 微信风格输入框 */}
            <div className="relative cosmic-input-bar p-3">
              {/* 功能工具栏 */}
              <div className="flex items-center gap-3 mb-3 pb-2 border-b border-[#f0f0f0]">
                {/* 表情 */}
                <button 
                  className={`p-2 rounded hover:bg-[#141c40] transition-colors ${showEmojiPicker ? 'text-[#a78bfa]' : 'text-[#5a6899] hover:text-[#8892c0]'}`} 
                  title="表情"
                  onClick={(e) => {
                    e.stopPropagation();
                    setShowEmojiPicker(!showEmojiPicker);
                  }}
                >
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10"></circle>
                    <path d="M8 14s1.5 2 4 2 4-2 4-2"></path>
                    <line x1="9" y1="9" x2="9.01" y2="9"></line>
                    <line x1="15" y1="9" x2="15.01" y2="9"></line>
                  </svg>
                </button>
                
                {/* 图片 */}
                <button
                  onClick={() => {
                    const input = window.document.createElement('input');
                    input.type = 'file';
                    input.accept = 'image/*';
                    input.onchange = (e) => {
                      const file = (e.target as HTMLInputElement).files?.[0];
                      if (file) {
                        const reader = new FileReader();
                        reader.onload = (event) => {
                          const base64 = event.target?.result as string;
                          setPendingGifs(prev => [...prev, base64]);
                        };
                        reader.readAsDataURL(file);
                      }
                    };
                    input.click();
                  }}
                  className="p-2 rounded hover:bg-[#141c40] text-[#5a6899] hover:text-[#8892c0] transition-colors"
                  title="图片"
                >
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                    <circle cx="8.5" cy="8.5" r="1.5"></circle>
                    <polyline points="21 15 16 10 5 21"></polyline>
                  </svg>
                </button>
                
                {/* 语音 */}
                <button 
                  className={`p-2 rounded hover:bg-[#141c40] transition-colors ${voiceMode ? 'text-[#a78bfa]' : 'text-[#5a6899] hover:text-[#8892c0]'}`} 
                  title={voiceMode ? '关闭语音模式' : '开启语音模式'}
                  onClick={() => setVoiceMode(!voiceMode)}
                >
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"></path>
                    <path d="M19 10v2a7 7 0 0 1-14 0v-2"></path>
                    <line x1="12" y1="19" x2="12" y2="23"></line>
                    <line x1="8" y1="23" x2="16" y2="23"></line>
                  </svg>
                </button>
                
                <div className="flex-1"></div>
                
                {/* 电话 */}
                <button className="p-2 rounded hover:bg-[#141c40] text-[#5a6899] hover:text-[#8892c0] transition-colors" title="电话">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"></path>
                  </svg>
                </button>
              </div>

              <div className="flex items-end gap-3">
                <div
                  className={`flex-1 flex flex-col gap-2 transition-all ${isDraggingOver ? 'scale-[1.02]' : ''}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                  }}
                  onDragEnter={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDraggingOver(true);
                  }}
                  onDragLeave={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDraggingOver(false);
                  }}
                  onDrop={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDraggingOver(false);
                    const files = e.dataTransfer.files;
                    if (files.length > 0) {
                      for (let i = 0; i < files.length; i++) {
                        const file = files[i];
                        if (file.type.startsWith('image/')) {
                          const reader = new FileReader();
                          reader.onload = (event) => {
                            const base64 = event.target?.result as string;
                            setPendingGifs(prev => [...prev, base64]);
                          };
                          reader.readAsDataURL(file);
                        }
                      }
                    }
                  }}
                >
                  {pendingGifs.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {pendingGifs.map((gifUrl, index) => (
                        <div key={index} className="relative group">
                          <img 
                            src={gifUrl} 
                            alt="" 
                            className="w-12 h-12 object-cover rounded-lg"
                          />
                          <button
                            onClick={() => setPendingGifs(prev => prev.filter((_, i) => i !== index))}
                            className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 rounded-full text-white text-xs flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                          >
                            ×
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  <textarea
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        handleSendMessage();
                      }
                    }}
                    placeholder={isDraggingOver ? '松开以添加图片' : '输入消息...（可直接拖入图片）'}
                    className={`flex-1 px-4 py-2 border rounded-lg text-sm resize-none focus:outline-none bg-[#141c40] text-[#e8eeff] placeholder:text-[#3a4578] cosmic-input transition-all ${isDraggingOver ? 'border-[#7c3aed] border-2 border-dashed' : 'border-[#1e2d5a] focus:border-[#7c3aed]'}`}
                    rows={1}
                  />
                </div>
                <button
                  onClick={handleSendMessage}
                  disabled={isTyping || (!inputValue.trim() && pendingGifs.length === 0)}
                  className="px-5 py-2 neon-send-btn rounded-lg text-sm font-medium transition-all"
                >
                  发送
                </button>
              </div>
            </div>
          </>
        )}

        {activeNav === 'discover' && (
          <div className="flex-1 relative overflow-hidden" style={{ background: '#06091f' }}>
            {/* 底层网格 */}
            <div className="absolute inset-0 hex-grid-overlay" />
            {/* 星点 */}
            <div className="constellation-dots" />
            {/* 极光团 */}
            <div className="aurora-blob aurora-blob-purple" style={{ top: '5%',  left: '-8%'  }} />
            <div className="aurora-blob aurora-blob-cyan"   style={{ bottom: '0%', right: '-12%' }} />
            <div className="aurora-blob aurora-blob-pink"   style={{ top: '45%', left: '38%'  }} />
            <div className="aurora-blob aurora-blob-indigo" style={{ top: '25%', right: '18%' }} />
            {/* 扫描光线 */}
            <div className="scan-line" />
            {/* 上浮粒子 */}
            {([
              { s:3, l:'10%', b:'8%',  c:'#a78bfa', d:9,  dl:0   },
              { s:2, l:'24%', b:'15%', c:'#67e8f9', d:11, dl:1.5 },
              { s:4, l:'41%', b:'6%',  c:'#f472b6', d:8,  dl:3   },
              { s:2, l:'57%', b:'12%', c:'#a78bfa', d:13, dl:0.7 },
              { s:3, l:'70%', b:'9%',  c:'#67e8f9', d:10, dl:2.2 },
              { s:2, l:'84%', b:'18%', c:'#f472b6', d:9,  dl:4   },
              { s:3, l:'18%', b:'32%', c:'#67e8f9', d:12, dl:1   },
              { s:2, l:'63%', b:'28%', c:'#a78bfa', d:8,  dl:5   },
              { s:3, l:'88%', b:'42%', c:'#f472b6', d:11, dl:2.8 },
              { s:2, l:'35%', b:'45%', c:'#67e8f9', d:14, dl:0.3 },
            ] as {s:number;l:string;b:string;c:string;d:number;dl:number}[]).map((p,i) => (
              <div key={i} className="sparkle" style={{
                width:p.s, height:p.s, left:p.l, bottom:p.b,
                background:p.c, boxShadow:`0 0 ${p.s*3}px ${p.c}`,
                animationDuration:`${p.d}s`, animationDelay:`${p.dl}s`,
              }} />
            ))}
            {/* 中心装饰内容 */}
            <div className="absolute inset-0 flex flex-col items-center justify-center select-none">
              {/* 水晶图标 */}
              <div className="relative mb-8">
                <div style={{ position:'absolute', top:'50%', left:'50%', transform:'translate(-50%,-50%)',
                  width:140, height:140, borderRadius:'50%',
                  background:'radial-gradient(circle, rgba(124,58,237,0.28) 0%, transparent 70%)',
                  animation:'glow-pulse 3.5s ease-in-out infinite' }}
                />
                <svg width="80" height="80" viewBox="0 0 100 100" fill="none"
                  className="crystal-icon" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="cg1" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%"   stopColor="#a78bfa"/>
                      <stop offset="40%"  stopColor="#67e8f9"/>
                      <stop offset="100%" stopColor="#f472b6"/>
                    </linearGradient>
                    <linearGradient id="cg2" x1="100%" y1="0%" x2="0%" y2="100%">
                      <stop offset="0%"   stopColor="#f472b6" stopOpacity="0.6"/>
                      <stop offset="100%" stopColor="#a78bfa" stopOpacity="0.3"/>
                    </linearGradient>
                  </defs>
                  {/* 外层菱形 */}
                  <path d="M50 4 L60 44 L96 50 L60 56 L50 96 L40 56 L4 50 L40 44 Z"
                    fill="url(#cg1)" opacity="0.9"/>
                  {/* 内层高光 */}
                  <path d="M50 18 L55 45 L82 50 L55 55 L50 82 L45 55 L18 50 L45 45 Z"
                    fill="url(#cg2)"/>
                  {/* 中心光点 */}
                  <circle cx="50" cy="50" r="6" fill="white" opacity="0.85"/>
                </svg>
              </div>
              {/* 标题 */}
              <h2 className="shimmer-text text-3xl font-light mb-2"
                style={{ letterSpacing:'0.25em' }}>探索深空</h2>
              <p className="text-[#4a5580] text-xs tracking-[0.3em] mb-5">EXPLORE THE COSMOS</p>
              {/* 分隔线 */}
              <div style={{ display:'flex', alignItems:'center', gap:10, marginBottom:20 }}>
                <div style={{ width:50, height:1,
                  background:'linear-gradient(90deg, transparent, #a78bfa)' }}/>
                <span style={{ color:'#67e8f9', fontSize:10 }}>✦</span>
                <div style={{ width:50, height:1,
                  background:'linear-gradient(90deg, #a78bfa, transparent)' }}/>
              </div>
              {/* 说明文 */}
              <p className="text-[#3a4578] text-xs tracking-widest">宇宙正在向你展开</p>
            </div>
          </div>
        )}

        {activeNav === 'me' && (
          <div className="flex-1 relative overflow-hidden" style={{ background: '#06091f' }}>
            {/* 底层网格 */}
            <div className="absolute inset-0 hex-grid-overlay" />
            {/* 星点 */}
            <div className="constellation-dots" />
            {/* 极光团 */}
            <div className="aurora-blob aurora-blob-purple" style={{ top: '-15%', left: '-18%' }} />
            <div className="aurora-blob aurora-blob-cyan"   style={{ top: '15%',  right: '-22%' }} />
            <div className="aurora-blob aurora-blob-pink"   style={{ bottom: '-8%', left: '8%' }} />
            {/* 上浮粒子 */}
            {([
              { s:3, l:'8%',  b:'22%', c:'#a78bfa', d:9,  dl:0   },
              { s:2, l:'22%', b:'38%', c:'#67e8f9', d:11, dl:2   },
              { s:4, l:'78%', b:'18%', c:'#f472b6', d:8,  dl:1   },
              { s:2, l:'68%', b:'48%', c:'#a78bfa', d:12, dl:3   },
              { s:3, l:'88%', b:'32%', c:'#67e8f9', d:10, dl:0.5 },
              { s:2, l:'4%',  b:'58%', c:'#f472b6', d:9,  dl:4   },
              { s:3, l:'92%', b:'65%', c:'#a78bfa', d:13, dl:1.8 },
              { s:2, l:'50%', b:'8%',  c:'#67e8f9', d:11, dl:2.5 },
            ] as {s:number;l:string;b:string;c:string;d:number;dl:number}[]).map((p,i) => (
              <div key={i} className="sparkle" style={{
                width:p.s, height:p.s, left:p.l, bottom:p.b,
                background:p.c, boxShadow:`0 0 ${p.s*3}px ${p.c}`,
                animationDuration:`${p.d}s`, animationDelay:`${p.dl}s`,
              }} />
            ))}
            {/* 扫描光线 */}
            <div className="scan-line" style={{ animationDelay: '3s' }} />
            {/* 主体内容 */}
            <div className="absolute inset-0 flex flex-col items-center justify-center select-none">
              {/* 头像 + 旋转环 */}
              <div className="relative flex items-center justify-center mb-8"
                style={{ width:200, height:200 }}>
                <div className="avatar-ring avatar-ring-outer" />
                <div className="avatar-ring avatar-ring-mid" />
                <div className="avatar-ring avatar-ring-inner" />
                {userAvatar.avatarUrl ? (
                  <img src={userAvatar.avatarUrl} alt={userAvatar.avatar}
                    className="w-24 h-24 rounded-xl object-cover relative z-10"
                    style={{ boxShadow:'0 0 28px rgba(124,58,237,0.65), 0 0 56px rgba(124,58,237,0.28)' }}
                  />
                ) : (
                  <div className="w-24 h-24 rounded-xl flex items-center justify-center text-white text-3xl font-medium relative z-10"
                    style={{
                      background:'linear-gradient(135deg,#4f46e5 0%,#7c3aed 100%)',
                      boxShadow:'0 0 28px rgba(124,58,237,0.65), 0 0 56px rgba(124,58,237,0.28)',
                    }}>
                    {userAvatar.avatar}
                  </div>
                )}
              </div>
              {/* 名称 */}
              <p className="shimmer-text text-2xl font-medium mb-1">{userAvatar.avatar}</p>
              <p className="text-[#4a5580] text-sm tracking-[0.3em] mb-5">深空旅行者</p>
              {/* 装饰分隔 */}
              <div style={{ display:'flex', alignItems:'center', gap:10 }}>
                <div style={{ width:36, height:1,
                  background:'linear-gradient(90deg,transparent,#a78bfa)' }}/>
                <span style={{ color:'#f472b6', fontSize:12 }}>✦</span>
                <div style={{ width:36, height:1,
                  background:'linear-gradient(90deg,#a78bfa,transparent)' }}/>
              </div>
            </div>
          </div>
        )}

        {activeNav === 'settings' && (
          <div className="flex-1 flex flex-col bg-[#06091f] overflow-hidden">
            <div className="h-[60px] flex items-center px-6 border-b border-[#1e2d5a] flex-shrink-0 cosmic-header">
              <button
                onClick={() => setActiveNav('chat')}
                className="p-2 rounded hover:bg-[#141c40] text-[#5a6899] hover:text-[#8892c0] transition-colors mr-2"
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="15 18 9 12 15 6"></polyline>
                </svg>
              </button>
              <span className="text-[#e8eeff] text-base font-medium">设置</span>
            </div>
            <div className="flex-1 overflow-y-auto flex items-start justify-center">
              <div className="px-6 py-8 w-full max-w-lg">
                <div className="flex flex-col items-center pt-[200px] pb-[200px] ml-[-20px] mr-[-20px] cosmic-chat-bg rounded-xl min-h-[calc(100vh-200px)]">
                  <button
                    onClick={() => {
                      const input = window.document.createElement('input');
                      input.type = 'file';
                      input.accept = 'image/*';
                      input.onchange = (e) => {
                        const file = (e.target as HTMLInputElement).files?.[0];
                        if (file) {
                          const reader = new FileReader();
                          reader.onload = (event) => {
                            const base64 = event.target?.result as string;
                            setSettingsEditingAvatar(base64);
                            setIsSettingsEditing(true);
                          };
                          reader.readAsDataURL(file);
                        }
                      };
                      input.click();
                    }}
                    className="w-32 h-32 rounded-xl cosmic-avatar-upload flex items-center justify-center overflow-hidden mb-4"
                  >
                    {(isSettingsEditing && settingsEditingAvatar) ? (
                      <img src={settingsEditingAvatar} alt="预览" className="w-full h-full object-cover" />
                    ) : userAvatar.avatarUrl ? (
                      <img src={userAvatar.avatarUrl} alt="预览" className="w-full h-full object-cover" />
                    ) : (
                      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#4a5580" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                        <circle cx="8.5" cy="8.5" r="1.5"></circle>
                        <polyline points="21 15 16 10 5 21"></polyline>
                      </svg>
                    )}
                  </button>
                  <span className="text-sm text-[#5a6899] mb-6">点击头像更换图片</span>
                  <div className="w-full ml-[30px] mr-[30px]">
                    <label className="text-sm text-[#8892c0] mb-1 block ml-[30px] mr-[30px]">昵称</label>
                    <input
                      type="text"
                      value={isSettingsEditing ? settingsEditingName : userAvatar.avatar}
                      onChange={(e) => {
                        setSettingsEditingName(e.target.value);
                        setIsSettingsEditing(true);
                      }}
                      className="w-[450px] ml-[30px] mr-[30px] px-4 py-3 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] text-base placeholder:text-[#3a4578] cosmic-input"
                      placeholder="输入昵称"
                    />
                  </div>

                  {/* ─── API 配置分隔线 ─── */}
                  <div className="w-full ml-[30px] mr-[30px] mt-8 mb-4">
                    <div className="flex items-center gap-3 mb-4">
                      <div className="flex-1 h-px bg-[#1e2d5a]"></div>
                      <span className="text-xs text-[#5a6899] tracking-widest">API 配置</span>
                      <div className="flex-1 h-px bg-[#1e2d5a]"></div>
                    </div>
                  </div>

                  {/* ANTHROPIC_API_KEY */}
                  <div className="w-full ml-[30px] mr-[30px] mb-4">
                    <label className="text-sm text-[#8892c0] mb-1 block ml-[30px] mr-[30px]">ANTHROPIC_API_KEY</label>
                    <input
                      type="password"
                      value={configAnthropicKey}
                      onChange={(e) => setConfigAnthropicKey(e.target.value)}
                      className="w-[450px] ml-[30px] mr-[30px] px-4 py-3 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] text-base placeholder:text-[#3a4578] cosmic-input"
                      placeholder="sk-..."
                    />
                  </div>

                  {/* RUNNINGHUB_API_KEY */}
                  <div className="w-full ml-[30px] mr-[30px] mb-4">
                    <label className="text-sm text-[#8892c0] mb-1 block ml-[30px] mr-[30px]">RUNNINGHUB_API_KEY</label>
                    <input
                      type="password"
                      value={configRunninghubKey}
                      onChange={(e) => setConfigRunninghubKey(e.target.value)}
                      className="w-[450px] ml-[30px] mr-[30px] px-4 py-3 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] text-base placeholder:text-[#3a4578] cosmic-input"
                      placeholder="sk-..."
                    />
                  </div>

                  {/* QIANWEN_API_KEY */}
                  <div className="w-full ml-[30px] mr-[30px] mb-4">
                    <label className="text-sm text-[#8892c0] mb-1 block ml-[30px] mr-[30px]">QIANWEN_API_KEY</label>
                    <input
                      type="password"
                      value={configQianwenKey}
                      onChange={(e) => setConfigQianwenKey(e.target.value)}
                      className="w-[450px] ml-[30px] mr-[30px] px-4 py-3 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] text-base placeholder:text-[#3a4578] cosmic-input"
                      placeholder="sk-..."
                    />
                  </div>
                </div>
              </div>
            </div>
            <div className="p-4 cosmic-input-bar">
              <div className="max-w-md mx-auto">
                {configMessage && (
                  <div className={`text-sm text-center mb-3 ${configMessage.includes('失败') ? 'text-red-400' : 'text-green-400'}`}>
                    {configMessage}
                  </div>
                )}
                <button
                  onClick={async () => {
                    let hasChanges = false;

                    if (isSettingsEditing) {
                      const response = await api.saveUserProfile({
                        name: settingsEditingName || '我',
                        avatarUrl: settingsEditingAvatar
                      });
                      if (response.success && response.profile) {
                        _setUserAvatar({
                          avatar: response.profile.name,
                          avatarUrl: response.profile.avatarUrl ? `${API_BASE_URL}${response.profile.avatarUrl}` : undefined
                        });
                        setIsSettingsEditing(false);
                        hasChanges = true;
                      }
                    }

                    const configToSave: Record<string, string> = {};
                    if (configAnthropicKey && !configAnthropicKey.startsWith('***')) {
                      configToSave.anthropic_api_key = configAnthropicKey;
                    }
                    if (configRunninghubKey && !configRunninghubKey.startsWith('***')) {
                      configToSave.runninghub_api_key = configRunninghubKey;
                    }
                    if (configQianwenKey && !configQianwenKey.startsWith('***')) {
                      configToSave.qianwen_api_key = configQianwenKey;
                    }

                    if (Object.keys(configToSave).length > 0) {
                      setConfigSaving(true);
                      const configResponse = await api.saveConfig(configToSave);
                      setConfigSaving(false);
                      if (configResponse.success) {
                        setConfigMessage('API 配置已保存并生效');
                        hasChanges = true;
                        setConfigLoaded(false);
                      } else {
                        setConfigMessage('保存失败: ' + (configResponse.error || '未知错误'));
                      }
                    }

                    if (!hasChanges) {
                      setConfigMessage('没有需要保存的更改');
                    }
                    setTimeout(() => setConfigMessage(''), 3000);
                  }}
                  disabled={!isSettingsEditing && !configAnthropicKey && !configRunninghubKey && !configQianwenKey}
                  className={`w-full py-3 rounded-lg transition-all ${(isSettingsEditing || configAnthropicKey || configRunninghubKey || configQianwenKey) ? 'neon-send-btn' : 'bg-[#1a2035] text-[#3a4578] cursor-not-allowed'}`}
                >
                  {configSaving ? '保存中...' : '保存修改'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* ─── 日记视图 ──────────────────────────────────────────────── */}
        {activeNav === 'diary' && (
          <div className="flex-1 flex flex-col bg-[#06091f] overflow-hidden">
            <div className="h-[60px] flex items-center justify-between px-6 border-b border-[#1e2d5a] flex-shrink-0 cosmic-header">
              <span className="text-[#e8eeff] text-base font-medium">
                {currentDiaryDate || '日记'}
              </span>
              <button
                onClick={handleGenerateDiary}
                disabled={isDiaryGenerating}
                className={`px-4 py-1.5 rounded-lg text-sm transition-all ${isDiaryGenerating ? 'bg-[#1a2035] text-[#3a4578] cursor-not-allowed' : 'neon-send-btn'}`}
              >
                {isDiaryGenerating ? '生成中...' : '生成今日日记'}
              </button>
            </div>

            {currentDiaryEntry ? (
              <div className="flex-1 overflow-y-auto px-8 py-6">
                {/* 日记卡片 - 宇宙主题 */}
                <div className="max-w-2xl mx-auto">
                  <div className="relative bg-gradient-to-br from-[#0d1230] via-[#12193d] to-[#0a0f28] rounded-xl overflow-hidden border border-[#2a3a7a]/40" style={{ boxShadow: '0 0 60px rgba(100, 80, 200, 0.15), 0 20px 60px rgba(0,0,0,0.5)' }}>
                    {/* 顶部星尘装饰 */}
                    <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-[#8b5cf6]/60 to-transparent"></div>

                    {/* 日记头部 */}
                    <div className="px-8 pt-6 pb-4 border-b border-[#2a3a7a]/30">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                          {/* 日期图标 */}
                          <div className="relative w-14 h-14 flex items-center justify-center">
                            <div className="absolute inset-0 rounded-lg bg-gradient-to-br from-[#6366f1]/20 to-[#8b5cf6]/20 border border-[#6366f1]/30"></div>
                            <div className="text-center">
                              <div className="text-xs text-[#8b5cf6] font-medium">{new Date(currentDiaryEntry.date).toLocaleDateString('zh-CN', { month: 'short' })}</div>
                              <div className="text-2xl font-bold text-[#e8e4f8]" style={{ textShadow: '0 0 20px rgba(139, 92, 246, 0.5)' }}>{new Date(currentDiaryEntry.date).getDate()}</div>
                            </div>
                          </div>
                          <div>
                            <p className="text-xs text-[#6b7280] tracking-widest uppercase">Cosmic Diary</p>
                            <h2 className="text-lg text-[#e8e4f8]" style={{ textShadow: '0 0 10px rgba(139, 92, 246, 0.3)' }}>
                              {currentDiaryEntry.date}
                            </h2>
                          </div>
                        </div>
                        <div className="text-right">
                          <p className="text-xs text-[#6b7280]">{new Date(currentDiaryEntry.generated_at).toLocaleDateString('zh-CN', { weekday: 'short' })}</p>
                          <p className="text-xs text-[#4b5563]">{new Date(currentDiaryEntry.generated_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}</p>
                        </div>
                      </div>
                    </div>

                    {/* 日记正文 */}
                    <div className="px-8 py-6">
                      <div className="prose prose-invert prose-sm max-w-none text-[#c4c9e2] leading-relaxed">
                        <ReactMarkdown>{currentDiaryEntry.content}</ReactMarkdown>
                      </div>
                    </div>

                    {/* 底部光效 */}
                    <div className="px-8 pb-4">
                      <div className="flex items-center gap-3">
                        <div className="h-px flex-1 bg-gradient-to-r from-[#6366f1]/0 via-[#6366f1]/30 to-[#6366f1]/0"></div>
                        <div className="flex items-center gap-1.5">
                          <div className="w-1.5 h-1.5 rounded-full bg-[#8b5cf6]" style={{ boxShadow: '0 0 8px #8b5cf6' }}></div>
                          <div className="w-1.5 h-1.5 rounded-full bg-[#a78bfa]" style={{ boxShadow: '0 0 6px #a78bfa' }}></div>
                          <div className="w-1.5 h-1.5 rounded-full bg-[#c4b5fd]" style={{ boxShadow: '0 0 4px #c4b5fd' }}></div>
                        </div>
                        <div className="h-px flex-1 bg-gradient-to-r from-[#6366f1]/0 via-[#6366f1]/30 to-[#6366f1]/0"></div>
                      </div>
                    </div>

                    {/* 角落光晕 */}
                    <div className="absolute top-0 right-0 w-32 h-32 bg-gradient-to-bl from-[#6366f1]/10 via-[#8b5cf6]/5 to-transparent rounded-bl-full"></div>
                    <div className="absolute bottom-0 left-0 w-24 h-24 bg-gradient-to-tr from-[#4f46e5]/10 to-transparent rounded-tr-full"></div>
                  </div>

                  {/* 底部时间戳 */}
                  <div className="mt-6 text-center text-xs text-[#3a4578]">
                    ✧ 生成于 {new Date(currentDiaryEntry.generated_at).toLocaleString('zh-CN')}
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-[#3a4578]">
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="mb-4 opacity-40">
                  <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path>
                  <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path>
                </svg>
                <p className="text-sm">{currentDiaryDate ? '该日暂无日记' : '从左侧选择日期，或生成今日日记'}</p>
              </div>
            )}
          </div>
        )}

        {/* ─── 朋友圈视图 ────────────────────────────────────────────── */}
        {activeNav === 'moments' && (
          <div className="flex-1 flex flex-col bg-[#06091f] overflow-hidden">
            <div className="h-[60px] flex items-center justify-between px-6 border-b border-[#1e2d5a] flex-shrink-0 cosmic-header">
              <span className="text-[#e8eeff] text-base font-medium">朋友圈</span>
              <button
                onClick={handleGenerateMoment}
                disabled={isMomentsGenerating}
                className={`px-4 py-1.5 rounded-lg text-sm transition-all ${isMomentsGenerating ? 'bg-[#1a2035] text-[#3a4578] cursor-not-allowed' : 'neon-send-btn'}`}
              >
                {isMomentsGenerating ? '生成中...' : '生成今日动态'}
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-6 py-4">
              {moments.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-[#3a4578]">
                  <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="mb-4 opacity-40">
                    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
                    <circle cx="9" cy="7" r="4"></circle>
                    <path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
                    <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
                  </svg>
                  <p className="text-sm">暂无动态，点击「生成今日动态」</p>
                </div>
              ) : (
                <div className="max-w-2xl mx-auto space-y-4">
                  {moments.map(moment => (
                    <div key={moment.id} className="flex gap-3 p-4 rounded-xl border border-[#1e2d5a]/60 bg-[#0a0f2e] hover:border-[#2a3870] transition-colors">
                      {/* 秦彻头像 */}
                      <div className="w-10 h-10 rounded-xl flex-shrink-0 flex items-center justify-center text-white text-sm font-medium"
                        style={{ background: 'linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%)' }}>
                        秦
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1.5">
                          <span className="text-sm font-medium text-[#a78bfa]">秦彻</span>
                          <span className={`text-xs px-1.5 py-0.5 rounded text-[#4a5580] border ${
                            moment.type === 'news' ? 'border-[#0ea5e9]/30 text-[#0ea5e9]' : 'border-[#7c3aed]/30 text-[#a78bfa]'
                          }`}>
                            {moment.type === 'news' ? '热点' : '感悟'}
                          </span>
                        </div>
                        <p className="text-sm text-[#c8d3f5] leading-relaxed whitespace-pre-wrap">{moment.content}</p>
                        {moment.image_url && (
                          <img
                            src={`${API_BASE_URL}${moment.image_url}`}
                            alt="配图"
                            className="mt-3 rounded-xl max-w-[320px] w-full object-cover"
                            style={{ maxHeight: 240 }}
                          />
                        )}
                        <div className="mt-2 text-xs text-[#3a4578]">
                          {new Date(moment.created_at).toLocaleString('zh-CN')}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {editingContact && (
          <div
            className="fixed inset-0 bg-black/50 flex items-center justify-center z-50"
            onClick={() => setEditingContact(null)}
          >
            <div 
              className="bg-[#0d1230] border border-[#2a3870] rounded-xl p-6 shadow-2xl"
              style={{ width: 320, boxShadow: '0 20px 60px rgba(0,0,0,0.7), 0 0 30px rgba(124,58,237,0.18)' }}
              onClick={(e) => e.stopPropagation()}
            >
              <h3 className="text-lg font-medium text-[#e8eeff] mb-4">修改联系人</h3>
              <div className="space-y-4">
                <div>
                  <span className="text-sm text-[#8892c0]">头像</span>
                  <div className="flex justify-center mt-2">
                  <button
                    onClick={() => {
                      const input = window.document.createElement('input');
                      input.type = 'file';
                      input.accept = 'image/*';
                      input.onchange = (e) => {
                        const file = (e.target as HTMLInputElement).files?.[0];
                        if (file) {
                          const reader = new FileReader();
                          reader.onload = (event) => {
                            const base64 = event.target?.result as string;
                            setEditingContact({ ...editingContact, avatarUrl: base64 });
                          };
                          reader.readAsDataURL(file);
                        }
                      };
                      input.click();
                    }}
                    className="w-24 h-24 rounded-xl cosmic-avatar-upload flex items-center justify-center overflow-hidden"
                  >
                    {editingContact.avatarUrl ? (
                      <img 
                        src={editingContact.avatarUrl} 
                        alt="预览" 
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="text-center">
                        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#4a5580" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="mx-auto mb-1">
                          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                          <circle cx="8.5" cy="8.5" r="1.5"></circle>
                          <polyline points="21 15 16 10 5 21"></polyline>
                        </svg>
                        <span className="text-xs text-[#5a6899]">点击上传</span>
                      </div>
                    )}
                  </button>
                  </div>
                </div>
                <div>
                  <label className="block text-sm text-[#8892c0] mb-1">名称</label>
                  <input
                    type="text"
                    value={editingContact.name}
                    onChange={(e) => setEditingContact({ ...editingContact, name: e.target.value })}
                    className="w-full px-3 py-2 border border-[#1e2d5a] rounded-lg focus:outline-none focus:border-[#7c3aed] bg-[#141c40] text-[#e8eeff] placeholder:text-[#3a4578]"
                    placeholder="输入名称"
                  />
                </div>
              </div>
              <div className="flex gap-3 mt-6">
                <button
                  onClick={() => setEditingContact(null)}
                  className="flex-1 px-4 py-2 border border-[#1e2d5a] rounded-lg text-[#8892c0] hover:bg-[#141c40] transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={async () => {
                    let updatedContact = editingContact;
                    
                    if (editingContact.avatarUrl && editingContact.avatarUrl.startsWith('data:')) {
                      const uploadResponse = await api.uploadAvatar(editingContact.avatarUrl, editingContact.id);
                      if (uploadResponse.success && uploadResponse.url) {
                        updatedContact = {
                          ...editingContact,
                          avatarUrl: `${API_BASE_URL}${uploadResponse.url}`
                        };
                      }
                    }
                    
                    const newContacts = contacts.map(c => 
                      c.id === updatedContact.id ? updatedContact : c
                    );
                    setContacts(newContacts);
                    await api.saveContacts(newContacts);
                    setEditingContact(null);
                  }}
                  className="flex-1 px-4 py-2 neon-send-btn rounded-lg transition-all"
                >
                  保存
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
