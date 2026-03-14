'use client';

import React, { useEffect, useRef, useState } from 'react';
import { animateCardSlideIn } from '@/utils/animations';

interface ReportData {
  total_papers: number;
  citation_network_density: number;
  seminal_papers: Array<{ reference: string; citation_count: number }>;
  decision_recommendations: string[];
  critical_additional_findings: Array<{
    title: string;
    finding: any;
  }>;
}

export default function FinalReport() {
  const sectionsRef = useRef<HTMLDivElement>(null);
  const [data, setData] = useState<ReportData | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchReport() {
      try {
        const res = await fetch('http://164.52.193.157/final-report', {
          method: 'POST',
        });
        if (res.ok) {
          const json = await res.json();
          if (json.status === 'success' && json.data) {
            setData(json.data);
          }
        }
      } catch (err) {
        console.error('Failed to fetch final report:', err);
      } finally {
        setIsLoading(false);
      }
    }
    fetchReport();
  }, []);

  useEffect(() => {
    if (data && sectionsRef.current) {
      const sections = sectionsRef.current.querySelectorAll('.report-section');
      animateCardSlideIn(Array.from(sections), 0.4, 0.1);
    }
  }, [data]);

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-lg font-semibold text-foreground">
        <span>Report Generation</span>
      </div>

      {isLoading || !data ? (
        <div className="text-xs text-textTertiary italic mt-4">
          Compiling report sections from live analysis...
        </div>
      ) : (
        <div ref={sectionsRef} className="space-y-4 mt-4">
          {/* Overview Section */}
          <div className="report-section p-4 bg-white border border-border shadow-sm">
            <p className="text-sm font-semibold text-foreground mb-2">Analysis Overview</p>
            <div className="flex gap-4 text-xs text-textSecondary">
              <div className="bg-gray-50 px-3 py-2 border border-border flex flex-col">
                <span className="text-textTertiary uppercase tracking-wider text-[10px] mb-1">Total Papers</span>
                <span className="font-semibold text-foreground text-sm">{data.total_papers}</span>
              </div>
              <div className="bg-gray-50 px-3 py-2 border border-border flex flex-col">
                <span className="text-textTertiary uppercase tracking-wider text-[10px] mb-1">Network Density</span>
                <span className="font-semibold text-foreground text-sm">{data.citation_network_density.toFixed(2)}</span>
              </div>
            </div>
          </div>

          {/* Seminal Papers */}
          {data.seminal_papers?.length > 0 && (
            <div className="report-section p-4 bg-white border border-border shadow-sm">
              <p className="text-sm font-semibold text-foreground mb-3">Seminal Papers Identified</p>
              <ul className="text-xs text-textSecondary space-y-2">
                {data.seminal_papers.slice(0, 5).map((paper, i) => (
                  <li key={i} className="flex gap-2 items-start border-b border-border/50 pb-2 last:border-0 last:pb-0">
                    <span className="text-primary font-bold mt-0.5">•</span>
                    <span className="line-clamp-2 leading-relaxed">{paper.reference}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Additional Findings */}
          {data.critical_additional_findings?.length > 0 && (
            <div className="report-section p-4 bg-white border border-border shadow-sm">
              <p className="text-sm font-semibold text-foreground mb-3">Critical Findings</p>
              <div className="space-y-3">
                {data.critical_additional_findings.filter(f => f.title).slice(0, 3).map((finding, i) => (
                  <div key={i} className="bg-gray-50 p-2 border border-border">
                    <p className="text-xs font-semibold text-foreground capitalize mb-1">{finding.title}</p>
                    <p className="text-[11px] text-textSecondary leading-relaxed break-words">
                      {typeof finding.finding === 'string' 
                        ? finding.finding 
                        : JSON.stringify(finding.finding).substring(0, 150) + '...'}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recommendations */}
          {data.decision_recommendations?.length > 0 && (
            <div className="report-section p-4 bg-white border border-l-[3px] border-l-primary border-border shadow-sm">
              <p className="text-sm font-semibold text-foreground mb-3">Strategic Recommendations</p>
              <ul className="text-xs text-textSecondary space-y-2">
                {data.decision_recommendations.map((rec, i) => (
                  <li key={i} className="flex gap-2 items-start">
                    <span className="text-primary font-bold">→</span>
                    <span className="leading-relaxed">{rec}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
