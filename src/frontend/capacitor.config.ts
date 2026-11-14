import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'app.rantchit.chat',
  appName: 'Rantchit',
  webDir: 'dist',
  server: {
    androidScheme: 'https',
    iosScheme: 'capacitor',
    hostname: 'localhost',
    allowNavigation: [],
  },
  android: {
    allowMixedContent: false,
    backgroundColor: '#07070f',
  },
  ios: {
    backgroundColor: '#07070f',
    contentInset: 'always',
  },
};

export default config;
