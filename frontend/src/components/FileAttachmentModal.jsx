import React, { useState, useRef, useEffect } from 'react';
import { api } from '../api';

export default function FileAttachmentModal({ caseId, onClose, attachments = [] }) {
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [notes, setNotes] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);
  
  const [currentAttachments, setCurrentAttachments] = useState(attachments);

  // Re-sync if props change
  useEffect(() => {
    setCurrentAttachments(attachments);
  }, [attachments]);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      handleUpload(e.target.files[0]);
    }
  };

  const handleUpload = async (file) => {
    if (file.size > 10 * 1024 * 1024) {
      alert("File is too large (max 10MB).");
      return;
    }

    // Supported mime types: 'application/pdf', 'image/jpeg', 'image/png', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    const allowedTypes = ['application/pdf', 'image/jpeg', 'image/png', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
    if (!allowedTypes.includes(file.type)) {
      alert("Unsupported file type. Please upload PDF, JPG, PNG, or DOCX.");
      return;
    }

    setIsUploading(true);
    setUploadProgress(10);

    try {
      // 1. Get presigned URL
      const { attachment_id, upload_url } = await api.post(`/cases/${caseId}/attachments/upload-url`, {
        original_filename: file.name,
        file_type: file.type,
        file_size_bytes: file.size
      });
      setUploadProgress(30);

      // 2. Upload directly to MinIO
      const uploadResponse = await fetch(upload_url, {
        method: 'PUT',
        body: file,
        headers: {
          'Content-Type': file.type
        }
      });

      if (!uploadResponse.ok) {
        throw new Error("Upload to storage failed");
      }
      setUploadProgress(70);

      // 3. Confirm upload
      const confirmedAttachment = await api.post(`/cases/${caseId}/attachments/confirm`, {
        attachment_id,
        file_size_bytes: file.size,
        notes: notes || undefined
      });
      
      setUploadProgress(100);
      setNotes(""); // Reset notes
      setCurrentAttachments(prev => [...prev, confirmedAttachment]);
      
    } catch (err) {
      console.error(err);
      alert("Upload failed: " + err.message);
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleDelete = async (attachmentId) => {
    try {
      await api.delete(`/cases/${caseId}/attachments/${attachmentId}`);
      setCurrentAttachments(prev => prev.filter(a => a.attachment_id !== attachmentId));
    } catch (err) {
      console.error(err);
      alert("Failed to delete attachment");
    }
  };

  const handleDownload = async (attachment) => {
    try {
      const { download_url } = await api.get(`/cases/${caseId}/attachments/${attachment.attachment_id}/download-url`);
      // Open in new tab to download/view
      window.open(download_url, '_blank');
    } catch (err) {
      console.error(err);
      alert("Failed to get download link");
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm" onClick={onClose}>
      <div 
        className="w-full max-w-[480px] bg-surface rounded-xl p-md shadow-[10px_10px_20px_#e3ded1,-10px_-10px_20px_#ffffff] flex flex-col gap-lg border border-outline-variant/30 relative"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex justify-between items-center">
          <h2 className="font-h3 text-h3 text-on-surface">Upload Documents</h2>
          <button 
            className="text-on-surface-variant hover:text-on-surface p-base rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff] flex items-center justify-center"
            onClick={onClose}
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>
        
        {/* Drag and Drop Zone */}
        <form 
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current && fileInputRef.current.click()}
          className={`shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] rounded-lg p-lg flex flex-col items-center justify-center gap-sm border-2 border-dashed ${dragActive ? 'border-primary' : 'border-outline-variant'} text-center cursor-pointer hover:border-primary transition-colors relative overflow-hidden`}
        >
          <input 
            type="file" 
            ref={fileInputRef} 
            onChange={handleChange} 
            className="hidden" 
            accept=".pdf,.jpg,.jpeg,.png,.docx"
          />
          {isUploading ? (
            <div className="flex flex-col items-center w-full px-lg">
              <span className="material-symbols-outlined animate-spin text-[48px] text-primary">sync</span>
              <p className="font-body-md text-on-surface mt-sm">Uploading... {uploadProgress}%</p>
              <div className="w-full bg-surface-variant h-2 rounded-full mt-sm overflow-hidden">
                <div className="bg-primary h-full transition-all duration-300" style={{ width: `${uploadProgress}%` }}></div>
              </div>
            </div>
          ) : (
            <>
              <span className="material-symbols-outlined text-[48px] text-primary" style={{ fontVariationSettings: "'FILL' 1" }}>cloud_upload</span>
              <p className="font-body-md text-on-surface">Drag files here or click to browse</p>
              <div className="flex gap-xs mt-sm flex-wrap justify-center">
                <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">PDF</span>
                <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">JPG</span>
                <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">PNG</span>
                <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">DOCX</span>
              </div>
            </>
          )}
        </form>

        {/* Note Input */}
        <div className="flex flex-col gap-xs">
          <label className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest pl-xs" htmlFor="note-input">Optional Note for next upload</label>
          <input 
            className="w-full bg-surface-dim border-none rounded-lg p-sm shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] text-on-surface focus:ring-2 focus:ring-primary focus:outline-none font-body-md" 
            id="note-input" 
            placeholder="Add a note (e.g., 'Discharge Summary')..." 
            type="text"
            value={notes}
            onChange={e => setNotes(e.target.value)}
          />
        </div>
        
        {/* File List */}
        <div className="flex flex-col gap-sm max-h-[200px] overflow-y-auto pr-sm">
          <h3 className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest sticky top-0 bg-surface z-10 py-1">Attached Files ({currentAttachments.length})</h3>
          
          {currentAttachments.length === 0 && (
            <p className="text-on-surface-variant text-sm italic">No files attached yet.</p>
          )}

          {currentAttachments.map((att, idx) => (
            <div key={idx} className="flex items-center justify-between shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff] rounded-lg p-sm bg-surface cursor-pointer group" onClick={() => handleDownload(att)}>
              <div className="flex items-center gap-sm">
                <div className="w-10 h-10 rounded-full bg-surface-variant shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] flex items-center justify-center text-primary group-hover:text-secondary transition-colors">
                  <span className="material-symbols-outlined">{att.file_type.includes('image') ? 'image' : 'description'}</span>
                </div>
                <div className="flex flex-col">
                  <span className="font-body-md text-on-surface truncate max-w-[200px]">{att.original_filename}</span>
                  <div className="flex items-center gap-2">
                     <span className="font-label-caps text-label-caps text-on-surface-variant">{(att.file_size_bytes / 1024 / 1024).toFixed(2)} MB</span>
                     {att.notes && <span className="font-label-caps text-label-caps text-tertiary truncate max-w-[120px]">- {att.notes}</span>}
                  </div>
                </div>
              </div>
              <button 
                className="text-error p-xs rounded-full hover:bg-error-container transition-colors flex items-center justify-center"
                onClick={(e) => { e.stopPropagation(); handleDelete(att.attachment_id); }}
              >
                <span className="material-symbols-outlined">close</span>
              </button>
            </div>
          ))}
        </div>
        
        {/* Action Button */}
        <button 
          className="w-full bg-primary-container text-on-primary-container font-h3 text-h3 py-sm rounded-full shadow-[10px_10px_20px_#e3ded1,-10px_-10px_20px_#ffffff] hover:opacity-90 active:shadow-[inset_4px_4px_8px_rgba(105,56,0,0.2)] transition-all flex items-center justify-center gap-sm"
          onClick={onClose}
        >
          <span>Done</span>
          <span className="material-symbols-outlined">check</span>
        </button>
      </div>
    </div>
  );
}
