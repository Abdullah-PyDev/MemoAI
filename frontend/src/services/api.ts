import axios from 'axios';
import { UploadResponse, AskPDFResponse } from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL;

if (!API_BASE_URL) {
  throw new Error("VITE_API_URL is not defined. Check your frontend/.env file.");
}
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 300000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export async function createConversation() {
  const response = await apiClient.post('/conversations');

  return response.data;
}

export async function getConversations() {
  const response = await apiClient.get('/conversations');

  return response.data;
}

export async function getConversation(conversationId: string) {
  const response = await apiClient.get(`/conversations/${conversationId}`);

  return response.data;
}

/**
 * Transcribe an audio recording
 * POST /transcribe
 */
export async function transcribeAudio(audioBlob: Blob): Promise<string> {
  const formData = new FormData();
  formData.append('file', audioBlob, 'recording.webm');

  const response = await apiClient.post<{ text: string }>(
    '/transcribe',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    }
  );

  return response.data.text;
}

export async function deleteConversation(conversationId: string) {
  const response = await apiClient.delete(
    `/conversations/${conversationId}`
  );

  return response.data;
}


export async function updateConversationTitle(
  conversationId: string,
  title: string
) {
  const response = await apiClient.patch(
    `/conversations/${conversationId}/title`,
    null,
    {
      params: {
        title,
      },
    }
  );

  return response.data;
}
/**
 * Upload a PDF file to the backend
 * POST /upload
 */
export async function uploadPDF(
  conversationId: string,
  file: File
): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await apiClient.post<UploadResponse>(
      `/upload?conversation_id=${conversationId}`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );

    return response.data;
  } catch (error) {
    console.error('PDF upload failed:', error);
    throw error;
  }
}
/**
 * Turn an axios failure into a message that is safe to show in the chat.
 */
function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response) {
      const detail = error.response.data?.detail;
      if (typeof detail === 'string' && detail) return detail;
      return `The server returned an error (${error.response.status}). Please try again.`;
    }
    if (error.code === 'ECONNABORTED') {
      return 'The request timed out. Please try again.';
    }
    return `Could not reach the server at ${API_BASE_URL}. Check that the backend is running.`;
  }
  return error instanceof Error ? error.message : 'Something went wrong.';
}

/**
 * Send a question about a PDF to the backend
 * POST /ask-pdf
 */
export async function askPDF(
  conversationId: string,
  question: string
): Promise<AskPDFResponse> {
  try {
    const response = await apiClient.post<AskPDFResponse>('/ask-pdf', {
      conversation_id: conversationId,
      question,
    });
    return response.data;
  } catch (error) {
    console.error('askPDF failed:', error);
    throw new Error(getErrorMessage(error));
  }
}

export { API_BASE_URL };
