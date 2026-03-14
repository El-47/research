'use client';

import React, { useState, useEffect, useRef } from 'react';
import { CrawlApiResponse, ResearchQuery, StageType, StageStatus } from '@/utils/types';
import TimelineCenter from './TimelineCenter';
import { animateTimelineCollapse } from '@/utils/animations';

interface ProcessingPhaseProps {
  query: ResearchQuery;
  crawlData: CrawlApiResponse | null;
  isCrawlLoading: boolean;
  onStageComplete: (stageId: StageType) => void;
  stageStatuses: Record<StageType, StageStatus>;
}

export default function ProcessingPhase({
  query,
  crawlData,
  isCrawlLoading,
  onStageComplete,
  stageStatuses,
}: ProcessingPhaseProps) {
  const [completedStages, setCompletedStages] = useState<StageType[]>([]);
  const [allComplete, setAllComplete] = useState(false);
  const timelineRef = useRef<HTMLDivElement>(null);

  // Simulate stage progression once, then hold on last stage while waiting for API success
  useEffect(() => {
    const stageIds: StageType[] = ['crawler', 'nlp', 'agents', 'graph', 'rag', 'report'];
    const delays = [0, 3000, 6000, 9000, 13500, 17000];

    setCompletedStages([]);
    setAllComplete(false);

    const timerIds = stageIds.map((stageId, index) => {
      return setTimeout(() => {
        onStageComplete(stageId);
        setCompletedStages((prev) => [...prev, stageId]);
      }, delays[index]);
    });

    return () => {
      timerIds.forEach((timerId) => clearTimeout(timerId));
    };
  }, [onStageComplete]);

  return (
    <div className="relative min-h-screen bg-background bg-research-grid flex flex-col items-center justify-center px-4 py-12 overflow-hidden">
      {/* Subtle structural lines */}
      <div className="pointer-events-none absolute inset-0 z-0">
        <div className="absolute top-0 left-0 w-full h-px bg-border" />
        <div className="absolute bottom-0 left-0 w-full h-px bg-border" />
      </div>

      <div className="max-w-4xl w-full relative z-10">
        {/* Header */}
        <div className="mb-12 text-center">
          <h1 className="text-2xl font-semibold text-foreground mb-2 tracking-tight">Analyzing Research</h1>
          <p className="text-muted-foreground text-sm">{query.question}</p>
          <div className="mt-4 flex flex-wrap gap-2 justify-center">
            {query.keywords.map((keyword) => (
              <span key={keyword} className="px-3 py-1 bg-card border border-border text-foreground text-xs font-medium tracking-wide uppercase">
                {keyword}
              </span>
            ))}
          </div>
        </div>

        {/* Timeline */}
        <div ref={timelineRef} className="flex justify-center">
          <TimelineCenter
            query={query}
            crawlData={crawlData}
            isCrawlLoading={isCrawlLoading}
            completedStages={completedStages}
            allComplete={allComplete}
          />
        </div>

        {/* Status Footer */}
        <div className="mt-12 text-center text-xs text-muted-foreground uppercase tracking-wider">
          <p>Processing stage {Math.min(completedStages.length + 1, 7)} of 7</p>
          {isCrawlLoading && <p className="mt-2"></p>}
          {allComplete && !isCrawlLoading && <p className="mt-2 text-primary font-semibold">Research complete. Transitioning...</p>}
        </div>
      </div>
    </div>
  );
}
