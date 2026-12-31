import type { FoundTable, Upload } from "../api";
import { AttachButton } from "./attach-button";
import { DataChoice } from "./data-choice";
import { MessageBox } from "./message-box";
import { sendQuestion } from "./send-question";

type Props = {
  text: string;
  onText: (text: string) => void;
  uploads: Upload[];
  uploadId: string;
  onChoose: (uploadId: string) => void;
  onTable: (found: FoundTable) => void;
  onUpload: (upload: Upload) => void;
  onUploads: (uploads: Upload[]) => void;
  onStart: () => void;
};

export function Composer(props: Props) {
  const { text, onText, uploads, uploadId, onChoose, onTable, onUpload, onUploads, onStart } = props;

  async function send() {
    const { thread } = await sendQuestion({ text, upload_id: uploadId || null });
    onStart();
    window.location.hash = `chat/${thread}`;
  }

  return (
    <MessageBox text={text} onText={onText} placeholder="Ask anything about your data" onSend={send}>
      {(showProblem) => (
        <>
          <AttachButton uploadId={uploadId} onTable={onTable} onUpload={onUpload} onProblem={showProblem} />
          <DataChoice uploads={uploads} uploadId={uploadId} onChoose={onChoose} onUploads={onUploads} onProblem={showProblem} />
        </>
      )}
    </MessageBox>
  );
}
