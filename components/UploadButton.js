import { useState } from "react";
import { uploadFile } from "../lib/storage";

export default function UploadButton() {
  const [file, setFile] = useState(null);

  const handleUpload = async () => {
    if (file) {
      const url = await uploadFile(file);
      console.log("File uploaded! URL:", url);
    }
  };

  return (
    <div>
      <input type="file" onChange={(e) => setFile(e.target.files[0])} />
      <button onClick={handleUpload}>업로드</button>
    </div>
  );
}