import { useState } from "react";
import type { System } from "../api";
import { useCurrentRun, useRunList } from "../use-runs";
import { LiveTurn } from "./live-turn";
import { MessageBox } from "./message-box";
import { sendQuestion } from "./send-question";

type Props = { thread: string; version: number; onChange: () => void };

/** One chat: every earlier turn, then a box for the next message. */
export function ChatPage({ thread, version, onChange }: Props) {
  const [text, setText] = useState("");
  const [sent, setSent] = useState<string[]>([]);
  const saved = useRunList("chats", version)?.value?.filter((run) => run.thread === thread) ?? [];
  const working = useCurrentRun(version);
  const isHere = working?.thread === thread;
  const known = [thread, ...saved.map((run) => run.name), ...sent, ...(isHere ? [working.run_id] : [])];
  const names = [...new Set(known)];
  const last = saved[saved.length - 1];

  async function send() {
    const system = (last?.system as System) || "team";
    const { run_id } = await sendQuestion({ text, system, upload_id: last?.upload_id ?? null, thread });
    setSent([...sent, run_id]);
    setText("");
    onChange();
  }

  return (
    <>
      <div className="chat-scroll">
        <div className="chat">
          {names.map((name, place) => <LiveTurn key={name} runId={name} isLatest={place > 0 && place === names.length - 1} onEnd={onChange} />)}
        </div>
      </div>
      <div className="composer-place">
        <MessageBox
          text={text}
          onText={setText}
          placeholder={isHere ? "Working on your question" : "Ask a follow-up"}
          isBlocked={isHere || saved.length === 0}
          onSend={send}
        />
      </div>
    </>
  );
}
