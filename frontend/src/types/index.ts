export interface Message {
  role: 'user' | 'assistant';
  content: string;
  attachments?: string[];
}

export interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
  createdAt: number;
  updatedAt: number;
}

export interface ElectronAPI {
  selectFile: () => Promise<{ canceled: boolean; filePaths: string[] }>;
  selectFolder: () => Promise<{ canceled: boolean; filePaths: string[] }>;
  saveFile: (options: { defaultName: string; filters: { name: string; extensions: string[] }[] }) => Promise<{ canceled: boolean; filePath?: string }>;
  showMessage: (options: { type: string; title: string; message: string }) => Promise<void>;
  openPath: (path: string) => Promise<string>;
  onMenuAction: (callback: (action: string) => void) => void;
  readFile: (filePath: string) => Promise<{ success: boolean; content?: string; path?: string; error?: string }>;
  saveBackgroundImage: (data: string) => Promise<{ success: boolean; path?: string; error?: string }>;
  loadBackgroundImage: () => Promise<{ success: boolean; content?: string; error?: string }>;
}

declare global {
  interface Window {
    electronAPI?: ElectronAPI;
  }
}