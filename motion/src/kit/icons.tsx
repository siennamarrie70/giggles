import React from 'react';

// Small line icons drawn in code (nothing borrowed), for thumbnails and markers: one stroke weight, round ends, 48x48.
// Agent 3B picks one by name for a card; an unknown name draws the "dot".
const P: Record<string, React.ReactNode> = {
  globe: (
    <>
      <circle cx={24} cy={24} r={16} />
      <ellipse cx={24} cy={24} rx={7} ry={16} />
      <path d="M8 24h32M11 15h26M11 33h26" />
    </>
  ),
  people: (
    <>
      <circle cx={18} cy={17} r={5.5} />
      <path d="M8 37c0-6 4.5-10 10-10s10 4 10 10" />
      <circle cx={32} cy={19} r={4.5} />
      <path d="M30 28c5 0 10 3 10 9" />
    </>
  ),
  server: (
    <>
      <rect x={10} y={9} width={28} height={9} rx={2} />
      <rect x={10} y={20} width={28} height={9} rx={2} />
      <rect x={10} y={31} width={28} height={9} rx={2} />
      <path d="M15 13.5h2M15 24.5h2M15 35.5h2" />
    </>
  ),
  phone: (
    <>
      <rect x={15} y={6} width={18} height={36} rx={3.5} />
      <path d="M21 10h6M22 37h4" />
    </>
  ),
  chart: (
    <>
      <path d="M8 40h32" />
      <path d="M13 40V28M21 40V22M29 40V16M37 40V9" />
    </>
  ),
  flag: (
    <>
      <path d="M13 42V7" />
      <path d="M13 9h20l-4 6 4 6H13" />
    </>
  ),
  building: (
    <>
      <path d="M10 41V13l14-6v34M24 41V17l14 5v19M7 41h34" />
      <path d="M15 17h4M15 23h4M15 29h4M29 26h4M29 32h4" />
    </>
  ),
  book: (
    <>
      <path d="M24 12c-4-3-10-4-16-3v29c6-1 12 0 16 3 4-3 10-4 16-3V9c-6-1-12 0-16 3z" />
      <path d="M24 12v29" />
    </>
  ),
  bolt: <path d="M27 5L12 27h11l-3 16 16-23H25l2-15z" />,
  rocket: (
    <>
      <path d="M24 5c7 6 9 15 6 25h-12c-3-10-1-19 6-25z" />
      <circle cx={24} cy={18} r={3.5} />
      <path d="M18 30l-5 7h7M30 30l5 7h-7M22 34v6M26 34v6" />
    </>
  ),
  home: (
    <>
      <path d="M7 23L24 9l17 14" />
      <path d="M12 19v21h24V19M20 40V29h8v11" />
    </>
  ),
  coin: (
    <>
      <circle cx={24} cy={24} r={16} />
      <path d="M29 17.5c-1.5-1.5-3.5-2-5.5-2-3 0-5.5 1.6-5.5 4.2 0 6 11 3 11 8.6 0 2.7-2.5 4.2-5.5 4.2-2.2 0-4.4-.8-6-2.4M24 12v4M24 32v4" />
    </>
  ),
  dot: <circle cx={24} cy={24} r={6} />,
};

export const ICONS = Object.keys(P);

export const Icon: React.FC<{name?: string; size: number; color: string; weight?: number}> = ({name, size, color, weight = 2.6}) => (
  <svg width={size} height={size} viewBox="0 0 48 48" fill="none" stroke={color} strokeWidth={weight} strokeLinecap="round" strokeLinejoin="round">
    {P[name ?? 'dot'] ?? P.dot}
  </svg>
);
