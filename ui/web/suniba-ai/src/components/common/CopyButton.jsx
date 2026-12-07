import { useState } from 'react';
import { CheckIcon } from '@heroicons/react/20/solid';

const COPY_ICON_URL = 'https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSb0e6jgH9MKFXVyOdjqtb-8Y2AGgtNybnD4g&s';

export default function CopyButton({ text, size = 'sm', label, className = '' }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async (e) => {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(text || '');
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text || '';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const px = size === 'xs' ? 14 : size === 'sm' ? 16 : 20;

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={label ? `Copy ${label}` : 'Copy'}
      className={`inline-flex items-center justify-center flex-shrink-0 rounded transition-opacity ${className}`}
    >
      {copied ? (
        <CheckIcon style={{ width: px, height: px }} className="text-green-500" />
      ) : (
        <img
          src={COPY_ICON_URL}
          alt="copy"
          style={{ width: px, height: px }}
          className="opacity-60 hover:opacity-100 transition-opacity"
          draggable={false}
        />
      )}
    </button>
  );
}
