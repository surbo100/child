import { db } from "./firebaseConfig";
import { collection, addDoc, query, where, getDocs } from "firebase/firestore";

// Firestore에 데이터 추가
export const uploadCertificate = async (userId, title, fileUrl) => {
  try {
    await addDoc(collection(db, "certificates"), {
      userId,
      title,
      fileUrl,
      createdAt: new Date(),
    });
  } catch (error) {
    console.error("Error adding document: ", error);
  }
};

// Firestore에서 데이터 읽기
export const getCertificates = async (userId) => {
  const q = query(collection(db, "certificates"), where("userId", "==", userId));
  const querySnapshot = await getDocs(q);
  return querySnapshot.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
};