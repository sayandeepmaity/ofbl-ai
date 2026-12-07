import { useState } from 'react';
import { ArrowDownTrayIcon, XMarkIcon, ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline';

async function downloadFile(item) {
  const filename = item.name || `attachment.${item.file_type || 'jpg'}`;
  try {
    const res = await fetch(item.url);
    if (!res.ok) throw new Error('fetch failed');
    const blob = await res.blob();
    const blobUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = blobUrl;
    a.download = filename;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      document.body.removeChild(a);
      URL.revokeObjectURL(blobUrl);
    }, 200);
  } catch {
    // Fallback: force download via hidden anchor pointing directly to URL
    const a = document.createElement('a');
    a.href = item.url;
    a.download = filename;
    a.target = '_blank';
    a.rel = 'noopener';
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => document.body.removeChild(a), 200);
  }
}

export default function AttachmentThumbnails({ mediaItems }) {
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [downloading, setDownloading] = useState(null); // item id being downloaded

  if (!mediaItems || mediaItems.length === 0) {
    return <span className="text-gray-400 text-xs">None</span>;
  }

  const visibleItems = mediaItems.slice(0, 3);
  const extraCount = mediaItems.length - 3;

  const openLightbox = (index, e) => {
    e.stopPropagation();
    setCurrentIndex(index);
    setLightboxOpen(true);
  };
  const closeLightbox = () => setLightboxOpen(false);
  const goToPrevious = () =>
    setCurrentIndex((p) => (p === 0 ? mediaItems.length - 1 : p - 1));
  const goToNext = () =>
    setCurrentIndex((p) => (p === mediaItems.length - 1 ? 0 : p + 1));

  const handleDownload = async (item, e) => {
    e.stopPropagation();
    setDownloading(item.id);
    await downloadFile(item);
    setDownloading(null);
  };

  const handleDownloadCurrent = async (e) => {
    e.stopPropagation();
    const item = mediaItems[currentIndex];
    setDownloading(item.id);
    await downloadFile(item);
    setDownloading(null);
  };

  return (
    <>
      <div className="flex items-center gap-1.5">
        {visibleItems.map((item, index) => (
          <div key={item.id} className="relative group/thumb flex-shrink-0">
            {/* Thumbnail — click to view */}
            <button
              type="button"
              onClick={(e) => openLightbox(index, e)}
              className="w-10 h-10 rounded-lg overflow-hidden bg-gray-100 block border border-gray-200 hover:border-indigo-300 transition-colors"
              title="Click to view"
            >
              <img
                src={item.url}
                alt={item.name || `Attachment ${index + 1}`}
                className="w-full h-full object-cover"
              />
            </button>

            {/* Download overlay — appears on hover */}
            <button
              type="button"
              onClick={(e) => handleDownload(item, e)}
              disabled={downloading === item.id}
              className="absolute inset-0 rounded-lg bg-black bg-opacity-60 opacity-0 group-hover/thumb:opacity-100 transition-opacity flex items-center justify-center"
              title="Download"
            >
              {downloading === item.id ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <ArrowDownTrayIcon className="h-4 w-4 text-white" />
              )}
            </button>
          </div>
        ))}

        {/* +N more pill */}
        {extraCount > 0 && (
          <button
            type="button"
            onClick={(e) => openLightbox(3, e)}
            className="w-10 h-10 rounded-lg bg-gray-100 border border-gray-200 flex items-center justify-center text-xs font-semibold text-gray-600 hover:bg-gray-200 transition-colors flex-shrink-0"
            title={`View all ${mediaItems.length} attachments`}
          >
            +{extraCount}
          </button>
        )}
      </div>

      {/* ── Lightbox ── */}
      {lightboxOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-90"
          onClick={closeLightbox}
        >
          <div onClick={(e) => e.stopPropagation()} className="relative flex items-center justify-center">
            {/* Close */}
            <button
              onClick={closeLightbox}
              className="absolute top-[-2.5rem] right-0 text-white hover:text-gray-300"
            >
              <XMarkIcon className="h-7 w-7" />
            </button>

            {/* Download current */}
            <button
              onClick={handleDownloadCurrent}
              disabled={downloading === mediaItems[currentIndex]?.id}
              className="absolute top-[-2.5rem] right-9 text-white hover:text-gray-300 flex items-center gap-1 text-sm"
              title="Download this image"
            >
              {downloading === mediaItems[currentIndex]?.id ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <ArrowDownTrayIcon className="h-5 w-5" />
              )}
            </button>

            {/* Prev */}
            {mediaItems.length > 1 && (
              <button
                onClick={goToPrevious}
                className="absolute left-[-3.5rem] text-white hover:text-gray-300"
              >
                <ChevronLeftIcon className="h-10 w-10" />
              </button>
            )}

            {/* Image */}
            <img
              src={mediaItems[currentIndex].url}
              alt={mediaItems[currentIndex].name || `Image ${currentIndex + 1}`}
              className="max-h-[85vh] max-w-[85vw] object-contain rounded-lg"
            />

            {/* Next */}
            {mediaItems.length > 1 && (
              <button
                onClick={goToNext}
                className="absolute right-[-3.5rem] text-white hover:text-gray-300"
              >
                <ChevronRightIcon className="h-10 w-10" />
              </button>
            )}

            {/* Counter */}
            {mediaItems.length > 1 && (
              <div className="absolute bottom-[-2rem] left-1/2 -translate-x-1/2 text-white text-sm font-medium">
                {currentIndex + 1} / {mediaItems.length}
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
