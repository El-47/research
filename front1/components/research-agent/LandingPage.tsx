'use client';

import React, { useState } from 'react';
import { ArrowUp } from 'lucide-react';
import { GraduationCap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Switch } from '@/components/ui/switch';

interface LandingPageProps {
  onStartResearch: (query: string, keywords: string[], maxPapers: number) => void;
}

export default function LandingPage({ onStartResearch }: LandingPageProps) {
  const [query, setQuery] = useState('');
  const [maxPapers, setMaxPapers] = useState(3);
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

      onStartResearch(query, keywords, maxPapers);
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
          
          {/* Max Papers Dropdown */}
          <div className="absolute left-2 -bottom-10 flex items-center gap-2">
            <label htmlFor="max-papers" className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Max Papers:
            </label>
            <select
              id="max-papers"
              value={maxPapers}
              onChange={(e) => setMaxPapers(Number(e.target.value))}
              className="text-xs border border-border bg-white text-foreground px-2 py-1 outline-none focus:border-primary transition-colors cursor-pointer appearance-none"
              style={{ borderRadius: 0 }}
            >
              <option value={1}>1</option>
              <option value={2}>2</option>
              <option value={3}>3</option>
            </select>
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

      {/* Analyze Mode Toggle — fixed bottom-left, no text */}
      <div className="fixed bottom-4 left-4 z-50 bg-white border border-border p-2 shadow-[0_2px_8px_rgba(0,0,0,0.08)] hidden md:block" title="Toggle Live Mode">
        <Switch
          checked={analyzeMode === 1}
          onCheckedChange={(checked: boolean) => handleModeChange(checked ? 1 : 0)}
          aria-label="Analyze Mode"
          className="border border-border"
        />
      </div>
    </div>
  );
}
