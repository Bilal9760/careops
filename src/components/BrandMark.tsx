import React from 'react';

interface BrandMarkProps {
  size?: 'sm' | 'md';
  onDark?: boolean;
}

export const BrandMark: React.FC<BrandMarkProps> = ({ size = 'md', onDark = false }) => {
  const boxClass = size === 'sm' ? 'w-7 h-7' : 'w-8 h-8';
  const iconSize = size === 'sm' ? 15 : 18;

  return (
    <span className="inline-flex items-center gap-2.5 whitespace-nowrap shrink-0">
      <span
        className={`${boxClass} rounded-md bg-sidebar border border-sidebar-border flex items-center justify-center shrink-0`}
        aria-hidden="true"
      >
        <svg width={iconSize} height={iconSize} viewBox="0 0 20 20" fill="none">
          <rect x="8" y="2" width="4" height="16" rx="1" fill="#81D4D8" />
          <rect x="2" y="8" width="16" height="4" rx="1" fill="#81D4D8" />
        </svg>
      </span>
      <span
        className={`font-headline text-[15px] font-bold tracking-tight leading-none ${
          onDark ? 'text-on-sidebar' : 'text-light-on-surface'
        }`}
      >
        CareOps <span className={onDark ? 'text-[#81D4D8]' : 'text-light-primary'}>AI</span>
      </span>
    </span>
  );
};
