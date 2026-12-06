import { useEffect, useRef, useState } from "react";

import type { Message, Session } from "../api/types";
import { formatTime } from "../lib/format";

interface Props {
  session: Session | null;
  messages: Message[];
  connected: boolean;
  busy: boolean;
  onSend: (text: string) => Promise<void>;
  onSnapshot: () => Promise<void>;
}

export function ConversationPanel({
  session,
  messages,
  connected,
  busy,
  onSend,
  onSnapshot,
}: Props) {
  const [text, setText] = useState("");
  const scroller = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (scroller.current) {
      scroller.current.scrollTop = scroller.current.scrollHeight;
    }
  }, [messages.length]);

  const submit = async () => {
    const value = text.trim();
    if (!value || busy) return;
    setText("");
    await onSend(value);
  };

  return (
    <section className="panel conversation">
      <header className="panel-header">
        <h2>Conversation</h2>
        <span className="tag">{session ? session.title : "no session"}</span>
      </header>

      <div className="messages" ref={scroller}>
        {messages.length === 0 ? (
          <div className="message system">
            <div className="message-role">system</div>
            <p>
              The control plane is reachable. Natural-language planning is not enabled in Phase 1.
              Use <code>/status</code> for a verified read-only system snapshot, or{" "}
              <code>/help</code> for available commands.
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <div key={message.id} className={`message ${message.role}`}>
              <div className="message-role">
                {message.role}
                <span className="message-time">{formatTime(message.created_at)}</span>
              </div>
              <p>{message.content}</p>
            </div>
          ))
        )}
      </div>

      <div className="composer">
        <div className="composer-hints">
          <button className="chip" onClick={() => void onSnapshot()} disabled={!connected || busy}>
            /status · snapshot
          </button>
          <button
            className="chip"
            onClick={() => setText("/help")}
            disabled={!connected || busy}
          >
            /help
          </button>
          <span className="muted">AI core: not configured</span>
        </div>
        <div className="composer-row">
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submit();
              }
            }}
            placeholder={connected ? "Type a command…" : "Backend disconnected"}
            disabled={!connected}
            aria-label="Message"
          />
          <button className="button primary" onClick={() => void submit()} disabled={!connected || busy}>
            Send
          </button>
        </div>
      </div>
    </section>
  );
}
