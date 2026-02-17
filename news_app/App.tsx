import React, { useState } from 'react';
import NewsBuilder from './components/NewsBuilder';
import { Layout, PenTool } from 'lucide-react';

const App: React.FC = () => {
  return (
    <div className="min-h-screen flex flex-col bg-gray-900 text-gray-100">
      {/* Header */}
      <header className="border-b border-gray-800 bg-gray-950/50 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="bg-red-600 p-2 rounded-lg">
              <Layout className="w-5 h-5 text-white" />
            </div>
            <h1 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-gray-400">
              News Card Generator
            </h1>
          </div>
          <div className="text-sm text-gray-400 hidden sm:block">
            Professional Template Editor
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex flex-col h-[calc(100vh-64px)] overflow-hidden">
        <NewsBuilder />
      </main>
    </div>
  );
};

export default App;