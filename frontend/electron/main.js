const { app, BrowserWindow, ipcMain, dialog, Menu } = require('electron');
const path = require('path');
const fs = require('fs');

let splashWindow = null;
let mainWindow = null;

function createSplashWindow() {
  splashWindow = new BrowserWindow({
    width: 1152,
    height: 736,
    resizable: false,
    frame: false,
    transparent: false,
    alwaysOnTop: true,
    center: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  });

  splashWindow.loadFile(path.join(__dirname, 'splash.html'));
  splashWindow.setMenu(null);
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1152,
    height: 736,
    minWidth: 900,
    minHeight: 580,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    frame: true,
    titleBarStyle: 'default'
  });

  const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged;

  if (isDev) {
    const port = process.env.VITE_PORT || '5173';
    mainWindow.loadURL(`http://localhost:${port}`);
    // mainWindow.webContents.openDevTools();
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'));
  }

  let mainReady = false;
  let splashDone = false;

  mainWindow.once('ready-to-show', () => {
    mainReady = true;
    if (splashDone) {
      mainWindow.show();
    }
  });

  ipcMain.on('splash-ready', () => {
    splashDone = true;
    if (splashWindow && !splashWindow.isDestroyed()) {
      splashWindow.close();
      splashWindow = null;
    }
    if (mainReady && mainWindow) {
      mainWindow.show();
    }
  });

  createMenu();
}

function createMenu() {
  Menu.setApplicationMenu(null);
}

app.whenReady().then(() => {
  createSplashWindow();
  createMainWindow();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createMainWindow();
  }
});

ipcMain.handle('select-file', async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openFile', 'multiSelections'],
    filters: [
      { name: '所有文件', extensions: ['*'] },
      { name: '文档', extensions: ['pdf', 'doc', 'docx', 'txt', 'md', 'ppt', 'pptx'] },
      { name: '表格', extensions: ['xls', 'xlsx', 'csv'] },
      { name: '图片', extensions: ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'] }
    ]
  });
  return result;
});

ipcMain.handle('select-folder', async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openDirectory']
  });
  return result;
});

ipcMain.handle('save-file', async (event, { defaultName, filters }) => {
  const result = await dialog.showSaveDialog(mainWindow, {
    defaultPath: defaultName,
    filters: filters
  });
  return result;
});

ipcMain.handle('show-message', async (event, { type, title, message }) => {
  const { dialog } = require('electron');
  if (type === 'info') {
    dialog.showMessageBox(mainWindow, { type: 'info', title, message });
  } else if (type === 'error') {
    dialog.showErrorBox(title, message);
  }
});

ipcMain.handle('read-file', async (event, filePath) => {
  try {
    const content = fs.readFileSync(filePath);
    return { success: true, content: content.toString('base64'), path: filePath };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

const getBackgroundImagePath = () => {
  const userDataPath = app.getPath('userData');
  return path.join(userDataPath, 'chat_backgrounds.json');
};

ipcMain.handle('save-background-image', async (event, data) => {
  try {
    const imagePath = getBackgroundImagePath();
    fs.writeFileSync(imagePath, data, 'utf-8');
    return { success: true, path: imagePath };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

ipcMain.handle('load-background-image', async () => {
  try {
    const imagePath = getBackgroundImagePath();
    if (fs.existsSync(imagePath)) {
      const content = fs.readFileSync(imagePath, 'utf-8');
      return { success: true, content };
    }
    return { success: false, error: 'File not found' };
  } catch (error) {
    return { success: false, error: error.message };
  }
});