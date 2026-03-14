'use client';

import React, { useEffect, useRef } from 'react';
import { CrawlApiResponse, ResearchQuery } from '@/utils/types';
import { animateGridStagger } from '@/utils/animations';

interface CrawlerPhase2Props {
  query: ResearchQuery;
  apiData?: CrawlApiResponse | null;
  isLoading?: boolean;
}

export default function CrawlerPhase2({ query, apiData, isLoading = false }: CrawlerPhase2Props) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (containerRef.current && apiData?.aggregated_extraction?.papers?.length) {
      animateGridStagger(containerRef.current, '.paper-grid-item', 0.5);
    }
  }, [apiData]);

  const papers = apiData?.aggregated_extraction?.papers ?? [];

  return (
    <div className="space-y-8">
      {/* Summary Stats */}
      <div className="grid grid-cols-2 gap-4">
        <StatCard
          label="Papers Found"
          value={(apiData?.discovered ?? 0).toString()}
          color="#2196F3"
        />
        <StatCard
          label="Saved"
          value={(apiData?.saved ?? 0).toString()}
          color="#2196F3"
        />
      </div>

      {/* Paper Cards */}
      <div ref={containerRef} className="grid grid-cols-1 gap-4">
        {isLoading && (
          <div className="paper-grid-item p-4 bg-white border border-gray-200 rounded-lg">
            <p className="text-sm text-textSecondary">Loading papers...</p>
          </div>
        )}

        {!isLoading && papers.length > 0 && papers.map((paper) => (
          <div
            key={paper.paper_id}
            className="paper-grid-item p-4 bg-white border border-gray-200 rounded-lg hover:shadow-lg hover:border-blue-300 transition-all cursor-pointer"
          >
            <h3 className="font-semibold text-foreground mb-2 text-balance">{paper.title}</h3>
            <div className="mb-3">
              <span className="px-2 py-1 bg-blue-50 text-blue-700 rounded text-xs">{paper.topic || query.question}</span>
            </div>
            <p className="text-xs text-textTertiary mb-3 line-clamp-4">{paper.abstract}</p>
            <button
              onClick={(e) => {
                e.stopPropagation()
                const sessionId = "mindmap_" + paper.paper_id
                localStorage.setItem("mindmap_session_id", sessionId)
                localStorage.setItem("mindmap_paper", JSON.stringify({
                  paper_id: paper.paper_id,
                  title: paper.title ?? "",
                  abstract: paper.abstract ?? "",
                  methodology: paper.methodology ?? "",
                  results: paper.results ?? "",
                  conclusion: paper.conclusion ?? "",
                  claims: Array.isArray(paper.claims) ? paper.claims : [],
                  datasets: Array.isArray(paper.datasets) ? paper.datasets : []
                }))
                window.open("/mindmap", "_blank")
              }}
              className="mt-3 px-3 py-1.5 bg-blue-50 hover:bg-blue-100 
                         border border-blue-200 rounded-none text-xs font-medium 
                         text-blue-700 transition-colors"
            >
              View Mindmap
            </button>
          </div>
        ))}

        {!isLoading && papers.length === 0 && (
          <div className="paper-grid-item p-4 bg-white border border-gray-200 rounded-lg">
            <p className="text-sm text-textSecondary">No papers found in API response.</p>
          </div>
        )}
      </div>

      <div className="text-center text-sm text-textTertiary py-8">
        Showing {papers.length} of {papers.length} papers
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  color,
}: {
  label: string;
  value: string;
  color: string;
}) {
  return (
    <div
      className="p-4 bg-white border-x-4 border-y-0 rounded-lg"
      style={{
        borderColor: color,
        boxShadow: `inset 0 1px 0 ${color}55, inset 0 -1px 0 ${color}55`,
      }}
    >
      <p className="text-xs text-textTertiary mb-1">{label}</p>
      <p className="text-2xl font-bold" style={{ color }}>
        {value}
      </p>
    </div>
  );
}
