import React, { useEffect, useRef, useState } from 'react';
import { Camera, Loader2, Mic, Search, Square, Upload, X } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { apiRequest, ApiError } from '@/lib/api';
import { useQuery } from '@tanstack/react-query';
import type { AICapabilities, SearchInterpretResponse, TranscribeResponse } from '@/types/api';

interface AISearchModalProps {
  initialMode: 'voice' | 'image';
  initialText?: string;
  onClose: () => void;
}

export function AISearchModal({ initialMode, initialText = '', onClose }: AISearchModalProps) {
  const navigate = useNavigate();
  const [mode, setMode] = useState<'voice' | 'image'>(initialMode);
  const [text, setText] = useState(initialText);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [interpreting, setInterpreting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sttInfo, setSttInfo] = useState<string | null>(null);
  const [recordSeconds, setRecordSeconds] = useState(0);

  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [pendingClarification, setPendingClarification] = useState<SearchInterpretResponse | null>(null);
  const [followUpText, setFollowUpText] = useState('');

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const dialog = useRef<HTMLDialogElement>(null);
  const controller = useRef<AbortController | null>(null);
  const [requestingMic, setRequestingMic] = useState(false);
  const { data: caps } = useQuery({
    queryKey: ['search', 'capabilities'],
    queryFn: () => apiRequest<AICapabilities>('/api/v1/search/capabilities'),
    staleTime: 60_000,
  });

  useEffect(() => {
    const element = dialog.current!;
    const pending = new AbortController();
    controller.current = pending;
    element.showModal();
    return () => {
      pending.abort();
      element.close();
      if (timerRef.current) window.clearInterval(timerRef.current);
      const recorder = mediaRecorderRef.current;
      if (recorder) {
        recorder.onstop = null;
        recorder.stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  useEffect(() => () => {
    if (imagePreview) URL.revokeObjectURL(imagePreview);
  }, [imagePreview]);

  const startRecording = async () => {
    setError(null);
    const signal = controller.current!.signal;
    setRequestingMic(true);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (signal.aborted) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = async () => {
        mr.stream.getTracks().forEach(t => t.stop());
        if (signal.aborted) return;
        if (timerRef.current) window.clearInterval(timerRef.current);
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        if (blob.size < 500) {
          setError('Đoạn ghi âm quá ngắn. Vui lòng nói rõ hơn và thử lại.');
          return;
        }
        setTranscribing(true);
        setSttInfo(null);
        try {
          const fd = new FormData();
          fd.append('audio', blob, 'voice.webm');
          const res = await apiRequest<TranscribeResponse>('/api/v1/search/transcribe', {
            method: 'POST',
            body: fd, signal: controller.current?.signal,
          });
          if (res.transcript) {
            setText(res.transcript);
            const label = res.provider === 'gemini' ? 'Gemini API' : 'Whisper cục bộ';
            setSttInfo(res.fallback_notice || `Đã nhận diện bằng ${label} (${res.latency_ms} ms).`);
          } else {
            setError('Không nghe rõ nội dung. Bạn có thể nhập hoặc sửa văn bản bên dưới.');
          }
        } catch (err) {
          setError(err instanceof ApiError ? err.message : 'Không thể chuyển giọng nói thành văn bản.');
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
      setRecordSeconds(0);
      timerRef.current = window.setInterval(() => {
        setRecordSeconds((s) => {
          if (s + 1 >= 20) {
            stopRecording();
            return 20;
          }
          return s + 1;
        });
      }, 1000);
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      setError('Không thể truy cập micro. Vui lòng cấp quyền micro cho trình duyệt hoặc nhập từ khóa trực tiếp.');
    } finally {
      setRequestingMic(false);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
    setRecording(false);
  };

  const handleFileChange = (file: File | null) => {
    setError(null);
    if (!file) {
      setImageFile(null);
      setImagePreview(null);
      return;
    }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError('Ảnh vượt quá 5MB.');
      return;
    }
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
  };

  const navigateWithResult = (res: SearchInterpretResponse, rawQuery: string) => {
    const params = new URLSearchParams();
    if (res.intent.normalized_query) params.set('q', res.intent.normalized_query);
    if (res.intent.category_slug) params.set('category', res.intent.category_slug);
    if (res.intent.min_price) params.set('min_price', String(res.intent.min_price));
    if (res.intent.max_price) params.set('max_price', String(res.intent.max_price));

    onClose();
    navigate(`/tim-kiem?${params.toString()}`, {
      state: { aiInterpret: res, rawQuery },
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const activeInput = pendingClarification ? followUpText.trim() : text.trim();
    if (!activeInput && (mode !== 'image' || !imageFile)) {
      setError(
        pendingClarification
          ? 'Vui lòng nhập thêm thông tin làm rõ để AI tiếp tục tìm kiếm.'
          : 'Vui lòng ghi âm/nhập mô tả hoặc tải lên một ảnh sản phẩm.'
      );
      return;
    }
    setInterpreting(true);
    try {
      const fd = new FormData();
      if (activeInput) fd.append('text', activeInput);
      if (mode === 'image' && imageFile) fd.append('image', imageFile);
      if (pendingClarification) {
        fd.append('previous_intent', JSON.stringify(pendingClarification.intent));
      }

      const res = await apiRequest<SearchInterpretResponse>('/api/v1/search/interpret', {
        method: 'POST',
        body: fd, signal: controller.current?.signal,
      });

      if (res.requires_clarification || Boolean(res.intent.clarification_needed)) {
        setPendingClarification(res);
        setFollowUpText('');
        return;
      }

      navigateWithResult(res, pendingClarification ? `${text.trim()} ${activeInput}`.trim() : activeInput);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Không thể phân tích tìm kiếm AI lúc này.');
    } finally {
      setInterpreting(false);
    }
  };

  return (
    <dialog ref={dialog} aria-labelledby="search-title" onCancel={onClose}
      className="search-dialog m-auto rounded-2xl text-bm-text">
      <div className="bg-white rounded-2xl border border-bm-border shadow-xl w-full max-w-lg overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-bm-border bg-bm-bg">
          <div className="flex items-center gap-2">
            <h2 id="search-title" className="text-lg font-semibold">Tìm sản phẩm</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng tìm kiếm AI"
            className="p-1.5 rounded-lg hover:bg-white cursor-pointer"
          >
            <X className="h-5 w-5 text-bm-text-muted" />
          </button>
        </div>

        <div className="flex border-b border-bm-border px-5 pt-2 gap-2">
          <button
            type="button"
            onClick={() => setMode('voice')}
            className={`inline-flex items-center gap-2 px-3 py-2 text-sm font-medium border-b-2 cursor-pointer ${
              mode === 'voice'
                ? 'border-bm-primary text-bm-primary'
                : 'border-transparent text-bm-text-muted hover:text-bm-text'
            }`}
          >
            <Mic className="h-4 w-4" />
            Giọng nói
          </button>
          <button
            type="button"
            disabled={recording || transcribing || requestingMic}
            onClick={() => setMode('image')}
            className={`inline-flex items-center gap-2 px-3 py-2 text-sm font-medium border-b-2 cursor-pointer ${
              mode === 'image'
                ? 'border-bm-primary text-bm-primary'
                : 'border-transparent text-bm-text-muted hover:text-bm-text'
            }`}
          >
            <Camera className="h-4 w-4" />
            Hình ảnh
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {mode === 'voice' && (
            <div className="rounded-xl bg-bm-bg border border-bm-border p-4 flex flex-col items-center text-center">
              <button
                type="button"
                onClick={recording ? stopRecording : startRecording}
                aria-label={recording ? 'Dừng ghi âm' : 'Bắt đầu ghi âm'}
                disabled={transcribing || requestingMic}
                className={`w-16 h-16 rounded-full flex items-center justify-center transition-colors cursor-pointer ${
                  recording
                    ? 'bg-bm-sale text-white'
                    : 'bg-bm-primary hover:bg-bm-primary-hover text-white'
                }`}
              >
                {transcribing ? (
                  <Loader2 className="h-7 w-7 animate-spin" />
                ) : recording ? (
                  <Square className="h-6 w-6" />
                ) : (
                  <Mic className="h-7 w-7" />
                )}
              </button>
              <p className="text-sm font-medium text-bm-text mt-3">
                {transcribing
                  ? 'Đang chuyển giọng nói thành chữ…'
                  : recording
                  ? `Đang ghi âm (${recordSeconds}s / 20s) — Bấm để dừng`
                  : requestingMic ? 'Đang chờ quyền micro…' : 'Bấm để nói (tối đa 20 giây)'}
              </p>
              {sttInfo && (
                <p className="text-xs font-medium text-bm-primary mt-1">{sttInfo}</p>
              )}
              <p className="text-xs text-bm-text-muted mt-1">
                Ví dụ “áo khoác đi Đà Lạt dưới 500 nghìn”
              </p>
              <p className="mt-3 text-xs text-bm-text-muted">
                {caps?.message
                  ? caps.message
                  : caps?.gemini_stt_ready === false
                  ? 'Whisper xử lý giọng nói trên máy chủ của Băng Market.'
                  : 'Khi dừng ghi âm, bản ghi có thể được gửi đến Google Gemini để chuyển thành chữ.'}
              </p>
            </div>
          )}

          {mode === 'image' && (
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleFileChange(e.dataTransfer.files?.[0] || null);
              }}
              className="rounded-xl border-2 border-dashed border-[#c0d0ee] bg-bm-bg p-4 text-center"
            >
              {caps && !caps.vision_ai_ready && (
                <p className="mb-3 rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-900">
                  {caps.message || 'Phân tích hình ảnh cục bộ hiện chưa bật — hệ thống sẽ dùng mô tả từ khóa nếu bạn nhập thêm.'}
                </p>
              )}
              {imagePreview ? (
                <div className="relative inline-block">
                  <img
                    src={imagePreview}
                    alt="Ảnh tìm kiếm"
                    className="max-h-48 rounded-lg border border-bm-border mx-auto object-contain"
                  />
                  <div className="mt-2 flex items-center justify-center gap-2">
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="text-xs px-3 py-1 rounded-md border border-bm-border bg-white hover:bg-bm-bg-soft cursor-pointer"
                    >
                      Đổi ảnh
                    </button>
                    <button
                      type="button"
                      onClick={() => handleFileChange(null)}
                      className="text-xs px-3 py-1 rounded-md border border-rose-200 text-bm-sale bg-white hover:bg-rose-50 cursor-pointer"
                    >
                      Xóa ảnh
                    </button>
                  </div>
                </div>
              ) : (
                <div className="py-4">
                  <Upload className="h-8 w-8 text-bm-primary mx-auto mb-2" />
                  <p className="text-sm font-medium text-bm-text">Kéo thả ảnh vào đây hoặc chọn từ máy</p>
                  <p className="text-xs text-bm-text-muted mt-1">Hỗ trợ JPG, PNG, WEBP (tối đa 5MB). Ảnh chỉ dùng tìm kiếm và xóa ngay sau xử lý.</p>
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="mt-3 px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
                  >
                    Chọn ảnh sản phẩm
                  </button>
                </div>
              )}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
              />
            </div>
          )}

          <div>
            <label htmlFor="intent-text" className="block text-xs font-semibold text-bm-text mb-1.5">
              {mode === 'voice'
                ? 'Nội dung tìm kiếm'
                : 'Mô tả bổ sung (tùy chọn)'}
            </label>
            <textarea
              id="intent-text" rows={2} maxLength={1000}
              value={text}
              onChange={(e) => {
                setText(e.target.value);
                if (pendingClarification) setPendingClarification(null);
              }}
              placeholder={
                mode === 'image'
                  ? 'Ví dụ: kiểu túi này nhưng màu đen, dưới 300k'
                  : 'Nhập hoặc chỉnh sửa câu tìm kiếm tiếng Việt...'
              }
              className="w-full rounded-xl border border-bm-border px-3.5 py-2.5 text-sm focus:border-bm-primary focus:outline-none"
            />
          </div>

          {pendingClarification && (
            <div className="rounded-xl border border-bm-primary/40 bg-bm-bg-soft p-3.5 space-y-2.5 text-xs">
              <p className="font-semibold text-bm-primary">
                AI cần làm rõ thêm: {pendingClarification.intent.clarification_needed || 'Bạn muốn tìm nhóm sản phẩm hoặc ngân sách cụ thể nào?'}
              </p>
              {pendingClarification.chips.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {pendingClarification.chips.map((c) => (
                    <span key={c.key} className="px-2 py-0.5 rounded-full bg-white border border-bm-border text-[11px] font-medium text-bm-text">
                      {c.label}
                    </span>
                  ))}
                </div>
              )}
              <div>
                <label htmlFor="clarify-followup" className="block font-semibold text-bm-text mb-1">
                  Bổ sung thông tin (giữ nguyên ngữ cảnh đã nhập)
                </label>
                <input
                  id="clarify-followup"
                  type="text"
                  value={followUpText}
                  onChange={(e) => setFollowUpText(e.target.value)}
                  placeholder="Ví dụ: áo khoác nam màu đen dưới 500k"
                  className="w-full rounded-lg border border-bm-border bg-white px-3 py-2 text-sm focus:border-bm-primary focus:outline-none"
                />
              </div>
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => navigateWithResult(pendingClarification, text.trim())}
                  className="text-xs font-semibold text-bm-primary hover:underline cursor-pointer"
                >
                  Bỏ qua và xem kết quả hiện tại →
                </button>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-bm-sale">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg text-sm font-medium border border-bm-border text-bm-text hover:bg-bm-bg cursor-pointer"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={interpreting || recording || transcribing || requestingMic}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold bm-btn-primary disabled:opacity-60 cursor-pointer"
            >
              {interpreting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              {interpreting
                ? 'AI đang phân tích...'
                : pendingClarification
                ? 'Cập nhật & Tiếp tục tìm'
                : 'Tìm với AI'}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  );
}
