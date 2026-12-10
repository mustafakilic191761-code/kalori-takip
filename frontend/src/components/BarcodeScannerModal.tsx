import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, Loader2, ScanBarcode, Search, X } from 'lucide-react';
import type { Food } from '../types/api';
import { api } from '../lib/api';
import { useModalBehavior } from '../lib/useModal';

interface BarcodeScannerModalProps {
  onClose: () => void;
  onFoodFound: (food: Food) => void;
}

interface DetectedBarcode {
  rawValue?: string;
}

interface BarcodeDetectorLike {
  detect: (source: ImageBitmapSource) => Promise<DetectedBarcode[]>;
}

type BarcodeDetectorConstructor = new (options?: {
  formats?: string[];
}) => BarcodeDetectorLike;

function getBarcodeDetectorCtor(): BarcodeDetectorConstructor | null {
  if (typeof window === 'undefined') return null;
  const ctor = (window as unknown as { BarcodeDetector?: BarcodeDetectorConstructor })
    .BarcodeDetector;
  return typeof ctor === 'function' ? ctor : null;
}

export const BarcodeScannerModal: React.FC<BarcodeScannerModalProps> = ({
  onClose,
  onFoodFound,
}) => {
  useModalBehavior(true, onClose);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const lookingUpRef = useRef(false);

  const [manualCode, setManualCode] = useState('');
  const [lookingUp, setLookingUp] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraInfo, setCameraInfo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => {
        try {
          t.stop();
        } catch {
          // ignore
        }
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  }, []);

  const handleLookup = useCallback(
    async (rawCode: string) => {
      const cleaned = rawCode.replace(/\D/g, '').trim();
      if (cleaned.length < 6) {
        setError('Lütfen en az 6 haneli geçerli bir barkod numarası gir (örn. EAN-13 / EAN-8).');
        return;
      }
      if (lookingUpRef.current) return;
      lookingUpRef.current = true;
      setLookingUp(true);
      setError(null);
      try {
        const food = await api.lookupBarcode(cleaned);
        stopCamera();
        onFoodFound(food);
        onClose();
      } catch (err) {
        const msg =
          err instanceof Error && err.message
            ? err.message
            : 'Bu barkod veritabanında ve Open Food Facts üzerinde bulunamadı.';
        setError(msg);
      } finally {
        lookingUpRef.current = false;
        setLookingUp(false);
      }
    },
    [onClose, onFoodFound, stopCamera]
  );

  const startCamera = useCallback(async () => {
    setError(null);
    setCameraInfo(null);

    const DetectorCtor = getBarcodeDetectorCtor();
    if (!DetectorCtor) {
      setCameraInfo(
        'Bu tarayıcıda (ör. iPhone Safari) canlı kamera barkod okuyucu yerleşik değil. Barkod numarasını aşağıdaki kutuya yazarak anında arayabilirsin.'
      );
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setCameraInfo(
        'Kamera erişimi bu ortamda kullanılamıyor (HTTPS gerekli). Barkod numarasını elle girebilirsin.'
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' } },
        audio: false,
      });
      streamRef.current = stream;
      setCameraActive(true);

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => {});
      }

      const detector = new DetectorCtor({
        formats: ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128'],
      });

      timerRef.current = window.setInterval(async () => {
        const video = videoRef.current;
        if (!video || video.readyState < 2 || lookingUpRef.current) return;
        try {
          const results = await detector.detect(video);
          const first = results.find((r) => r.rawValue && r.rawValue.trim().length >= 6);
          if (first?.rawValue) {
            setManualCode(first.rawValue.trim());
            await handleLookup(first.rawValue.trim());
          }
        } catch {
          // ignore transient frame decode errors
        }
      }, 300);
    } catch {
      stopCamera();
      setCameraInfo(
        'Kamera izni verilmedi veya kamera açılamadı. Barkod numarasını aşağıya elle yazabilirsin.'
      );
    }
  }, [handleLookup, stopCamera]);

  useEffect(() => {
    startCamera();
    return () => stopCamera();
  }, [startCamera, stopCamera]);

  const handleSubmitManual = (e: React.FormEvent) => {
    e.preventDefault();
    handleLookup(manualCode);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/80 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full sm:max-w-md bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom shadow-2xl space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-500/35 flex items-center justify-center shrink-0">
              <ScanBarcode className="w-5 h-5 text-emerald-400" />
            </div>
            <div>
              <h3 className="text-base font-bold text-zinc-50">Barkod Tara / Ara</h3>
              <p className="text-xs text-zinc-400">
                Market paketinin barkodunu okut veya EAN numarasını yaz
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg bg-zinc-800/80 text-zinc-400 hover:text-zinc-100"
            aria-label="Kapat"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Camera Viewport (when supported & active) */}
        <div className="relative rounded-2xl overflow-hidden bg-zinc-950 border border-zinc-800">
          {cameraActive ? (
            <div className="relative aspect-[4/3] w-full bg-black">
              <video
                ref={videoRef}
                playsInline
                muted
                autoPlay
                className="w-full h-full object-cover"
              />
              {/* Scanning guide frame */}
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                <div className="w-3/4 h-24 rounded-xl border-2 border-emerald-400/80 shadow-[0_0_0_9999px_rgba(0,0,0,0.45)] flex items-center justify-center">
                  <div className="w-full h-0.5 bg-emerald-400/90 animate-pulse" />
                </div>
              </div>
              <button
                type="button"
                onClick={stopCamera}
                className="absolute bottom-2.5 right-2.5 px-2.5 py-1.5 rounded-lg bg-zinc-950/85 border border-zinc-700 text-zinc-200 text-[11px] font-semibold flex items-center gap-1"
              >
                <CameraOff className="w-3.5 h-3.5" />
                Kamerayı Kapat
              </button>
            </div>
          ) : (
            <div className="p-4 text-center space-y-2">
              <Camera className="w-6 h-6 text-zinc-500 mx-auto" />
              <p className="text-xs text-zinc-400 leading-relaxed">
                {cameraInfo || 'Kamera kapalı. Barkod numarasını aşağıya yazabilirsin.'}
              </p>
              {getBarcodeDetectorCtor() && (
                <button
                  type="button"
                  onClick={startCamera}
                  className="px-3 py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-emerald-300 text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <Camera className="w-3.5 h-3.5" />
                  Kamerayı Aç
                </button>
              )}
            </div>
          )}
        </div>

        {/* Manual Barcode Input (100% iOS Safari friendly) */}
        <form onSubmit={handleSubmitManual} className="space-y-2.5">
          <label className="text-xs font-semibold text-zinc-300 block">
            Barkod Numarası (EAN-13 / EAN-8)
          </label>
          <div className="flex items-center gap-2">
            <input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={manualCode}
              onChange={(e) => {
                setManualCode(e.target.value.replace(/[^\d\s]/g, ''));
                if (error) setError(null);
              }}
              placeholder="Örn: 8690504012345"
              className="flex-1 rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm font-mono text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500"
            />
            <button
              type="submit"
              disabled={lookingUp || manualCode.replace(/\D/g, '').length < 6}
              className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 shrink-0"
            >
              {lookingUp ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Search className="w-4 h-4" />
              )}
              {lookingUp ? 'Aranıyor...' : 'Bul'}
            </button>
          </div>
        </form>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/35 text-rose-200 text-xs leading-relaxed">
            {error}
          </div>
        )}
      </div>
    </div>
  );
};
