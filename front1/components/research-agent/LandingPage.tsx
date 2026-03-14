'use client';

import React, { useState } from 'react';
import { ArrowUp } from 'lucide-react';
import { GraduationCap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';

interface LandingPageProps {
  onStartResearch: (query: string, keywords: string[]) => void;
}

export default function LandingPage({ onStartResearch }: LandingPageProps) {
  const [query, setQuery] = useState('');
  const [analyzeMode, setAnalyzeMode] = useState(() => {
    if (typeof window !== 'undefined') {
      const stored = localStorage.getItem('analyze-mode');
      return stored === '1' ? 1 : 0;
    }
    return 0;
  });

  const handleModeChange = (mode: number) => {
    setAnalyzeMode(mode);
    localStorage.setItem('analyze-mode', String(mode));
  };

  const handleStart = () => {
    if (query.trim()) {
      // Extract keywords from query
      const keywords = query
        .toLowerCase()
        .split(/[\s,]+/)
        .filter((word) => word.length > 2)
        .slice(0, 6);

      onStartResearch(query, keywords);
    }
  };

  const handleExampleClick = () => {
    const exampleQuery = 'What are the key innovations in transformer architectures and pre-training methods?';
    setQuery(exampleQuery);
  };

  return (
    <div className="relative min-h-screen bg-background bg-research-grid flex flex-col items-center justify-center px-4 py-10 overflow-hidden">
      {/* Subtle geometric accent lines */}
      <div className="pointer-events-none absolute inset-0 z-0">
        <div className="absolute top-0 left-0 w-full h-px bg-border" />
        <div className="absolute bottom-0 left-0 w-full h-px bg-border" />
        <div className="absolute top-0 left-1/4 w-px h-full bg-border/30" />
        <div className="absolute top-0 left-3/4 w-px h-full bg-border/30" />
      </div>

      <div className="max-w-4xl w-full relative z-10">
        {/* Header */}
        <div className="mb-8 text-center">
          <div className="inline-flex items-center justify-center gap-2">
            <span className="inline-flex text-primary shrink-0">
              <GraduationCap className="h-8 w-8 md:h-10 md:w-10" />
            </span>
            <h1 className="text-2xl sm:text-3xl md:text-4xl font-semibold text-foreground tracking-tight">
              What would you like to research?
            </h1>
          </div>
          <p className="mt-2 text-sm text-muted-foreground tracking-wide uppercase">
            AI-powered literature analysis workstation
          </p>
        </div>

        {/* Input Section */}
        <div className="relative mb-6 border border-border bg-card p-2 md:p-3 shadow-[0_1px_3px_rgba(0,0,0,0.06),0_0_0_1px_rgba(0,0,0,0.02)]">
          <div className="relative z-10">
            <Textarea
              id="query"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleStart();
                }
              }}
              placeholder="E.g., transformer architectures, machine learning interpretability..."
              className="min-h-24 md:min-h-32 border-transparent pr-16 md:pr-20 py-4 text-lg md:text-xl leading-relaxed resize-none focus-visible:ring-1 focus-visible:ring-primary/30 focus-visible:border-transparent bg-transparent"
            />
            <Button
              variant="ghost"
              onClick={handleStart}
              disabled={!query.trim()}
              className="absolute right-2 top-1/2 -translate-y-1/2 h-10 w-10 md:h-12 md:w-12 bg-transparent hover:bg-primary/5 shadow-none text-foreground/60 hover:text-primary cursor-pointer border border-transparent hover:border-primary/20 transition-all"
              aria-label="Start research"
            >
              <ArrowUp size={20} strokeWidth={2.5} />
            </Button>
          </div>
        </div>

        {/* Example Button */}
        <div className="flex justify-center">
          <Button
            variant="link"
            onClick={handleExampleClick}
            className="text-xs no-underline hover:no-underline cursor-pointer px-3 py-1.5 text-muted-foreground hover:text-primary transition-colors uppercase tracking-wider font-medium"
          >
            Try an example →
          </Button>
        </div>
      </div>

      {/* Analyze Mode Toggle — fixed bottom-left */}
      <div
        style={{
          position: 'fixed',
          bottom: 16,
          left: 16,
          zIndex: 50,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          padding: '6px 12px',
          background: '#FFFFFF',
          border: '1px solid #E2E5EA',
          boxShadow: '0 2px 8px rgba(0,0,0,0.08)',
          fontSize: 11,
          fontWeight: 600,
          color: '#1A1D23',
        }}
      >
        <span style={{ color: '#6B7280', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Mode</span>
        <button
          onClick={() => handleModeChange(0)}
          style={{
            padding: '3px 10px',
            background: analyzeMode === 0 ? '#2563EB' : '#F1F3F5',
            color: analyzeMode === 0 ? '#FFFFFF' : '#6B7280',
            border: '1px solid ' + (analyzeMode === 0 ? '#2563EB' : '#E2E5EA'),
            cursor: 'pointer',
            fontSize: 11,
            fontWeight: 600,
          }}
        >
          Cache
        </button>
        <button
          onClick={() => handleModeChange(1)}
          style={{
            padding: '3px 10px',
            background: analyzeMode === 1 ? '#2563EB' : '#F1F3F5',
            color: analyzeMode === 1 ? '#FFFFFF' : '#6B7280',
            border: '1px solid ' + (analyzeMode === 1 ? '#2563EB' : '#E2E5EA'),
            cursor: 'pointer',
            fontSize: 11,
            fontWeight: 600,
          }}
        >
          Live
        </button>
      </div>
    </div>
  );
}
