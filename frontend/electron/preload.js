const { contextBridge, ipcRenderer, shell } = require('electron');

const API_BASE_URL = 'http://127.0.0.1:5000';

contextBridge.exposeInMainWorld('electronAPI', {
  selectFile: () => ipcRenderer.invoke('select-file'),
  selectFolder: () => ipcRenderer.invoke('select-folder'),
  saveFile: (options) => ipcRenderer.invoke('save-file', options),
  showMessage: (options) => ipcRenderer.invoke('show-message', options),
  openPath: (path) => shell.openPath(path),
  onMenuAction: (callback) => ipcRenderer.on('menu-action', (event, action) => callback(action)),
  readFile: (filePath) => ipcRenderer.invoke('read-file', filePath),
  saveBackgroundImage: (data) => ipcRenderer.invoke('save-background-image', data),
  loadBackgroundImage: () => ipcRenderer.invoke('load-background-image'),
  splashReady: () => ipcRenderer.send('splash-ready'),

  api: {
    chat: async (message) => {
      const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message })
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error || 'API request failed');
      }
      return response.json();
    },
    reset: async () => {
      const response = await fetch(`${API_BASE_URL}/api/reset`, { method: 'POST' });
      return response.json();
    },
    getSkills: async () => {
      const response = await fetch(`${API_BASE_URL}/api/skills`);
      const data = await response.json();
      return data.skills || [];
    },
    getMemoryStats: async () => {
      const response = await fetch(`${API_BASE_URL}/api/memory/stats`);
      return response.json();
    },
    healthCheck: async () => {
      const response = await fetch(`${API_BASE_URL}/api/health`);
      return response.ok;
    }
  }
});