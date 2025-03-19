import { storage } from "./firebaseConfig";
import { ref, uploadBytes, getDownloadURL } from "firebase/storage";

export const uploadFile = async (file) => {
  const storageRef = ref(storage, `certificates/${file.name}`);
  await uploadBytes(storageRef, file);
  return getDownloadURL(storageRef);
};