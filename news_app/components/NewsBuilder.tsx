import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Upload, Type, Image as ImageIcon, Download, Move, Minus, Plus } from 'lucide-react';
import { ImageLayer, TextConfig } from '../types';

// ── Template configs ──────────────────────────────────────────────────────────
// Zones measured from the red elements in each template image.
//   IMAGE_ZONE: area inside the red L-frame where the article photo is placed
//   TEXT_ZONE:  the solid red rectangle at the bottom where the headline is drawn
const TEMPLATES = {
  square: {
    src: '/template-1080x1080.jpeg',
    // 1083×1080 actual pixels – measured from green box in boundary reference image
    IMAGE_ZONE: { left: 0.1311, top: 0.2037, right: 0.8153, bottom: 0.7454 },
    TEXT_ZONE:  { left: 0.1330, top: 0.8000, right: 0.8181, bottom: 0.9130 },
  },
  portrait: {
    src: '/template-1080x1350.jpeg',
    // 1080×1350 actual pixels – measured from green box in boundary reference image
    IMAGE_ZONE: { left: 0.1444, top: 0.1696, right: 0.7843, bottom: 0.7059 },
    TEXT_ZONE:  { left: 0.1537, top: 0.7785, right: 0.8407, bottom: 0.8689 },
  },
} as const;

type SizeKey = keyof typeof TEMPLATES;

// Read ?size=portrait from the URL (default: square)
function getSizeFromUrl(): SizeKey {
  if (typeof window !== 'undefined') {
    const p = new URLSearchParams(window.location.search);
    if (p.get('size') === 'portrait') return 'portrait';
  }
  return 'square';
}

const NewsBuilder: React.FC = () => {
  const canvasRef    = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const templateImgRef = useRef<HTMLImageElement | null>(null);
  const mainImgRef     = useRef<HTMLImageElement | null>(null);

  const [sizeKey]    = useState<SizeKey>(getSizeFromUrl);
  const cfg          = TEMPLATES[sizeKey];

  const [template, setTemplate]     = useState<string | null>(null);
  const [canvasSize, setCanvasSize] = useState({ width: 1080, height: sizeKey === 'portrait' ? 1350 : 1080 });

  const [mainImage, setMainImage] = useState<ImageLayer>({
    file: null, previewUrl: null,
    position: { x: 0.5, y: 0.5 },
    scale: 1, rotation: 0, opacity: 1,
  });

  const [headline, setHeadline] = useState<TextConfig>({
    content: 'اكتب نص الخبر العاجل هنا...',
    fontSize: 40,
    color: '#ffffff',
    position: { x: 0.5, y: 0.5 },
    align: 'right',
  });

  const [isDragging, setIsDragging] = useState<'main' | 'text' | null>(null);
  const [dragStart,  setDragStart]  = useState({ x: 0, y: 0 });

  // ─── Auto-load template on mount ─────────────────────────────────────────────
  useEffect(() => {
    const img = new Image();
    img.onload = () => {
      setCanvasSize({ width: img.width, height: img.height });
      templateImgRef.current = img;
      setTemplate(cfg.src);
    };
    img.src = cfg.src;
  }, [cfg.src]);

  // ─── Auto-load article data produced by the pipeline ─────────────────────────
  useEffect(() => {
    fetch('/article_data.json')
      .then(r => r.json())
      .then((data: Array<{ title: string; image_url: string }>) => {
        if (!data.length) return;
        const { title, image_url } = data[0];

        setHeadline(p => ({ ...p, content: title }));

        const img = new Image();
        img.onload = () => {
          mainImgRef.current = img;
          setMainImage(prev => ({
            ...prev,
            file: null,
            previewUrl: image_url,
            position: { x: 0.5, y: 0.5 },
            scale: 1,
          }));
        };
        img.src = image_url;
      })
      .catch(() => {});
  }, []);

  // ─── File upload ──────────────────────────────────────────────────────────────
  const handleImageUpload = (
    e: React.ChangeEvent<HTMLInputElement>,
    type: 'template' | 'main',
  ) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      if (type === 'template') {
        setCanvasSize({ width: img.width, height: img.height });
        templateImgRef.current = img;
        setTemplate(url);
      } else {
        mainImgRef.current = img;
        setMainImage(prev => ({ ...prev, file, previewUrl: url, position: { x: 0.5, y: 0.5 }, scale: 1 }));
      }
    };
    img.src = url;
  };

  // ─── Draw main image inside IMAGE_ZONE with edge fade ────────────────────────
  const drawMainImage = useCallback(
    (ctx: CanvasRenderingContext2D, img: HTMLImageElement) => {
      const { width, height } = canvasSize;
      const { IMAGE_ZONE } = cfg;

      const zoneX = Math.round(IMAGE_ZONE.left  * width);
      const zoneY = Math.round(IMAGE_ZONE.top   * height);
      const zoneW = Math.round((IMAGE_ZONE.right  - IMAGE_ZONE.left) * width);
      const zoneH = Math.round((IMAGE_ZONE.bottom - IMAGE_ZONE.top)  * height);

      const scaleX    = zoneW / img.width;
      const scaleY    = zoneH / img.height;
      const baseCover = Math.max(scaleX, scaleY) * mainImage.scale;

      const drawW = img.width  * baseCover;
      const drawH = img.height * baseCover;

      const panX = (mainImage.position.x - 0.5) * (drawW - zoneW);
      const panY = (mainImage.position.y - 0.5) * (drawH - zoneH);
      const imgX = (zoneW - drawW) / 2 - panX;
      const imgY = (zoneH - drawH) / 2 - panY;

      const offCanvas       = document.createElement('canvas');
      offCanvas.width       = zoneW;
      offCanvas.height      = zoneH;
      const offCtx          = offCanvas.getContext('2d')!;

      offCtx.save();
      offCtx.beginPath();
      offCtx.rect(0, 0, zoneW, zoneH);
      offCtx.clip();
      offCtx.drawImage(img, imgX, imgY, drawW, drawH);
      offCtx.restore();

      // Edge-fade mask
      const maskCanvas  = document.createElement('canvas');
      maskCanvas.width  = zoneW;
      maskCanvas.height = zoneH;
      const mCtx        = maskCanvas.getContext('2d')!;

      mCtx.fillStyle = 'black';
      mCtx.fillRect(0, 0, zoneW, zoneH);
      mCtx.globalCompositeOperation = 'destination-out';

      const fx   = zoneW * 0.06;   // soft left/right blend
      const fyT  = zoneH * 0.04;   // subtle top fade
      const fyB  = zoneH * 0.07;   // soft bottom blend into dark

      let g = mCtx.createLinearGradient(0, 0, fx, 0);
      g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      mCtx.fillStyle = g; mCtx.fillRect(0, 0, fx, zoneH);

      g = mCtx.createLinearGradient(zoneW, 0, zoneW - fx, 0);
      g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      mCtx.fillStyle = g; mCtx.fillRect(zoneW - fx, 0, fx, zoneH);

      g = mCtx.createLinearGradient(0, 0, 0, fyT);
      g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      mCtx.fillStyle = g; mCtx.fillRect(0, 0, zoneW, fyT);

      g = mCtx.createLinearGradient(0, zoneH, 0, zoneH - fyB);
      g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      mCtx.fillStyle = g; mCtx.fillRect(0, zoneH - fyB, zoneW, fyB);

      offCtx.globalCompositeOperation = 'destination-in';
      offCtx.drawImage(maskCanvas, 0, 0);

      ctx.drawImage(offCanvas, zoneX, zoneY);
    },
    [canvasSize, mainImage, cfg],
  );

  // ─── Draw text inside TEXT_ZONE ───────────────────────────────────────────────
  const drawText = useCallback(
    (ctx: CanvasRenderingContext2D) => {
      const { width, height } = canvasSize;
      const { TEXT_ZONE } = cfg;

      const zoneLeft  = Math.round(TEXT_ZONE.left   * width);
      const zoneRight = Math.round(TEXT_ZONE.right  * width);
      const zoneTop   = Math.round(TEXT_ZONE.top    * height);
      const zoneBot   = Math.round(TEXT_ZONE.bottom * height);
      const zoneW     = zoneRight - zoneLeft;
      const zoneH     = zoneBot   - zoneTop;

      // Inner padding so text doesn't touch the red rectangle edges
      const padH = Math.round(zoneH * 0.08);
      const padW = Math.round(zoneW * 0.04);
      const innerLeft  = zoneLeft  + padW;
      const innerRight = zoneRight - padW;
      const innerTop   = zoneTop   + padH;
      const innerBot   = zoneBot   - padH;
      const innerW     = innerRight - innerLeft;
      const innerH     = innerBot   - innerTop;

      ctx.save();
      ctx.beginPath();
      ctx.rect(innerLeft, innerTop, innerW, innerH);
      ctx.clip();

      ctx.fillStyle    = headline.color;
      ctx.direction    = 'rtl';
      ctx.textAlign    = 'right';
      ctx.textBaseline = 'middle';
      ctx.shadowColor  = 'rgba(0,0,0,0.7)';
      ctx.shadowBlur   = 4;
      ctx.shadowOffsetX = 1;
      ctx.shadowOffsetY = 1;

      const words = headline.content.split(' ');

      const wrapText = (size: number) => {
        ctx.font = `bold ${size}px 'Noto Sans Arabic', sans-serif`;
        const lineH = size * 1.35;
        const wrapped: string[] = [];
        let line = '';
        for (const word of words) {
          const test = line + word + ' ';
          if (ctx.measureText(test).width > innerW && line !== '') {
            wrapped.push(line.trimEnd());
            line = word + ' ';
          } else {
            line = test;
          }
        }
        wrapped.push(line.trimEnd());
        return { lines: wrapped, lineH, totalH: wrapped.length * lineH };
      };

      let fontSize = headline.fontSize;
      let result   = wrapText(fontSize);
      while (result.totalH > innerH && fontSize > 12) {
        fontSize -= 1;
        result = wrapText(fontSize);
      }

      const { lines, lineH, totalH } = result;
      const userOffsetY = (headline.position.y - 0.5) * innerH;
      const startY      = innerTop + (innerH - totalH) / 2 + lineH / 2 + userOffsetY;

      lines.forEach((l, i) => {
        ctx.fillText(l, innerRight, startY + i * lineH);
      });

      ctx.restore();
    },
    [canvasSize, headline, cfg],
  );

  // ─── Main draw ────────────────────────────────────────────────────────────────
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const tmpl = templateImgRef.current;
    if (tmpl && tmpl.complete) {
      ctx.drawImage(tmpl, 0, 0, canvas.width, canvas.height);
    } else {
      ctx.fillStyle = '#1a1a1a';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    const mImg = mainImgRef.current;
    if (mImg && mImg.complete && mainImage.previewUrl) {
      drawMainImage(ctx, mImg);
    }

    drawText(ctx);
  }, [template, mainImage, headline, canvasSize, drawMainImage, drawText]);

  useEffect(() => {
    const timer = setTimeout(draw, 50);
    return () => clearTimeout(timer);
  }, [draw]);

  // ─── Download ─────────────────────────────────────────────────────────────────
  const handleDownload = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const link    = document.createElement('a');
    link.download = `news-card-${sizeKey === 'portrait' ? '1080x1350' : '1080x1080'}.png`;
    link.href     = canvas.toDataURL('image/png');
    link.click();
  };

  // ─── Drag handlers ────────────────────────────────────────────────────────────
  const handleMouseDown = (e: React.MouseEvent, type: 'main' | 'text') => {
    e.preventDefault();
    setIsDragging(type);
    setDragStart({ x: e.clientX, y: e.clientY });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    const dx = e.clientX - dragStart.x;
    const dy = e.clientY - dragStart.y;
    const s  = 0.001;
    if (isDragging === 'main') {
      setMainImage(p => ({ ...p, position: { x: p.position.x + dx * s, y: p.position.y + dy * s } }));
    } else if (isDragging === 'text') {
      setHeadline(p => ({ ...p, position: { x: p.position.x + dx * s, y: p.position.y + dy * s } }));
    }
    setDragStart({ x: e.clientX, y: e.clientY });
  };

  const handleMouseUp = () => setIsDragging(null);

  // ─── UI ───────────────────────────────────────────────────────────────────────
  return (
    <div className="flex h-full flex-col lg:flex-row">

      {/* Sidebar */}
      <div className="w-full lg:w-80 bg-gray-900 border-r border-gray-800 p-5 overflow-y-auto space-y-6 shadow-2xl z-10">

        {/* Size badge */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold px-2 py-1 rounded bg-red-700 text-white uppercase tracking-wider">
            {sizeKey === 'portrait' ? '1080 × 1350' : '1080 × 1080'}
          </span>
          <a
            href={sizeKey === 'portrait' ? '/' : '/?size=portrait'}
            className="text-xs text-gray-400 underline hover:text-white"
          >
            Switch to {sizeKey === 'portrait' ? 'square' : 'portrait'}
          </a>
        </div>

        <hr className="border-gray-800" />

        {/* Template override */}
        <div className="space-y-3">
          <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider flex items-center gap-2">
            <Upload className="w-4 h-4" /> Template (auto-loaded)
          </h3>
          <div className="relative group">
            <input type="file" accept="image/*" onChange={(e) => handleImageUpload(e, 'template')}
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
            <div className={`border-2 border-dashed rounded-xl p-3 text-center transition-colors
              ${template ? 'border-green-500 bg-green-500/10' : 'border-gray-700 hover:border-red-500'}`}>
              {template
                ? <span className="text-green-400 text-sm font-medium">Template Loaded ✓</span>
                : <span className="text-gray-400 text-sm">Override Template</span>
              }
            </div>
          </div>
        </div>

        <hr className="border-gray-800" />

        {/* Main photo */}
        <div className="space-y-3">
          <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider flex items-center gap-2">
            <ImageIcon className="w-4 h-4" /> Article Photo
          </h3>
          <div className="relative group">
            <input type="file" accept="image/*" onChange={(e) => handleImageUpload(e, 'main')}
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
            <div className="bg-gray-800 rounded-lg p-3 text-center hover:bg-gray-700 border border-gray-700 cursor-pointer text-sm">
              {mainImage.previewUrl ? 'Change Photo' : 'Upload Photo'}
            </div>
          </div>
          {mainImage.previewUrl && (
            <div className="space-y-2">
              <div className="flex items-center justify-between bg-gray-800 p-2 rounded-lg border border-gray-700">
                <span className="text-xs text-gray-400 px-1">Zoom</span>
                <div className="flex items-center gap-2">
                  <button onClick={() => setMainImage(p => ({ ...p, scale: Math.max(0.5, p.scale - 0.05) }))} className="p-1 hover:bg-gray-700 rounded"><Minus className="w-3 h-3" /></button>
                  <span className="text-xs w-10 text-center">{Math.round(mainImage.scale * 100)}%</span>
                  <button onClick={() => setMainImage(p => ({ ...p, scale: p.scale + 0.05 }))} className="p-1 hover:bg-gray-700 rounded"><Plus className="w-3 h-3" /></button>
                </div>
              </div>
              <button onMouseDown={(e) => handleMouseDown(e, 'main')}
                className={`w-full flex items-center justify-center gap-2 p-2 rounded-lg border border-gray-700 text-xs
                  ${isDragging === 'main' ? 'bg-red-600 text-white' : 'bg-gray-800 hover:bg-gray-700'}`}>
                <Move className="w-3 h-3" /> Pan Photo
              </button>
            </div>
          )}
        </div>

        <hr className="border-gray-800" />

        {/* News text */}
        <div className="space-y-3">
          <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider flex items-center gap-2">
            <Type className="w-4 h-4" /> Headline
          </h3>
          <textarea
            value={headline.content}
            onChange={(e) => setHeadline(p => ({ ...p, content: e.target.value }))}
            className="w-full bg-gray-800 border border-gray-700 rounded-lg p-3 text-right min-h-[80px] text-white focus:ring-2 focus:ring-red-500 focus:outline-none resize-none text-sm"
            dir="rtl"
          />
          <div className="flex items-center gap-2">
            <div className="flex-1 flex items-center justify-between bg-gray-800 p-2 rounded-lg border border-gray-700">
              <span className="text-xs text-gray-400 px-1">Size</span>
              <input type="range" min="14" max="80" value={headline.fontSize}
                onChange={(e) => setHeadline(p => ({ ...p, fontSize: Number(e.target.value) }))}
                className="w-20" />
            </div>
            <button onMouseDown={(e) => handleMouseDown(e, 'text')}
              className={`px-3 py-2 rounded-lg border border-gray-700 text-xs
                ${isDragging === 'text' ? 'bg-red-600 text-white' : 'bg-gray-800 hover:bg-gray-700'}`}>
              <Move className="w-3 h-3" />
            </button>
          </div>
        </div>

        <button onClick={handleDownload}
          className="w-full bg-red-600 hover:bg-red-700 text-white py-3 rounded-xl font-bold flex items-center justify-center gap-2 transition-all mt-4">
          <Download className="w-4 h-4" /> Download
        </button>
      </div>

      {/* Canvas area */}
      <div
        className="flex-1 bg-gray-950 p-4 lg:p-8 overflow-hidden flex items-center justify-center relative cursor-move"
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        ref={containerRef}
      >
        <div className="relative shadow-2xl shadow-black">
          <canvas
            ref={canvasRef}
            width={canvasSize.width}
            height={canvasSize.height}
            className="max-w-full max-h-[85vh] w-auto h-auto object-contain bg-gray-900 border border-gray-800"
          />
        </div>
      </div>

    </div>
  );
};

export default NewsBuilder;
