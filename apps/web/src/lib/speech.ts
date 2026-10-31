// Thin wrapper over the browser's Web Speech API. Only Chrome and Edge ship recognition, so every
// caller must check `speechSupport()` first and keep a typed path that works without it.

type RecognitionResult = {
  0: { transcript: string };
  isFinal: boolean;
  length: number;
};
type RecognitionEvent = {
  resultIndex: number;
  results: ArrayLike<RecognitionResult>;
};
type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};
type RecognitionCtor = new () => Recognition;

export type ListenState = "listening" | "idle" | "denied" | "error";

function recognitionCtor(): RecognitionCtor | undefined {
  if (typeof window === "undefined") return undefined;
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? undefined;
}

export function speechSupport(): { recognition: boolean; synthesis: boolean } {
  return {
    recognition: Boolean(recognitionCtor()),
    synthesis:
      typeof window !== "undefined" &&
      Boolean(window.speechSynthesis) &&
      typeof SpeechSynthesisUtterance !== "undefined",
  };
}

/** Listens for one phrase. Calls `onResult` with the final transcript and returns a stop function. */
export function startListening(
  onResult: (text: string) => void,
  onState: (s: ListenState) => void,
): () => void {
  const Ctor = recognitionCtor();
  if (!Ctor) {
    onState("error");
    return () => {};
  }
  const recognition = new Ctor();
  recognition.lang = document.documentElement.lang || "en-IN";
  recognition.interimResults = false;
  recognition.continuous = false;
  let failed = false;
  let stopped = false;

  recognition.onstart = () => onState("listening");
  recognition.onresult = (event) => {
    let text = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) text += event.results[i][0].transcript;
    }
    text = text.trim();
    if (text && !stopped) onResult(text);
  };
  recognition.onerror = (event) => {
    if (event.error === "no-speech" || event.error === "aborted") return; // ends quietly as idle
    failed = true;
    onState(
      event.error === "not-allowed" || event.error === "service-not-allowed"
        ? "denied"
        : "error",
    );
  };
  recognition.onend = () => {
    if (!failed) onState("idle");
  };
  try {
    recognition.start();
  } catch {
    onState("error");
  }
  return () => {
    stopped = true;
    try {
      recognition.abort();
    } catch {
      // Already finished.
    }
  };
}

export function speak(text: string, onEnd?: () => void): void {
  if (!speechSupport().synthesis) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  if (onEnd) {
    utterance.onend = onEnd;
    utterance.onerror = onEnd;
  }
  window.speechSynthesis.speak(utterance);
}

export function stopSpeaking(): void {
  if (typeof window !== "undefined" && window.speechSynthesis)
    window.speechSynthesis.cancel();
}
