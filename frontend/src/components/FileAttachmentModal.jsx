import React from 'react';

export default function FileAttachmentModal({ onClose }) {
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
        <div className="shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] rounded-lg p-lg flex flex-col items-center justify-center gap-sm border-2 border-dashed border-outline-variant text-center cursor-pointer hover:border-primary transition-colors">
          <span className="material-symbols-outlined text-[48px] text-primary" style={{ fontVariationSettings: "'FILL' 1" }}>cloud_upload</span>
          <p className="font-body-md text-on-surface">Drag files here or click to browse</p>
          <div className="flex gap-xs mt-sm flex-wrap justify-center">
            <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">PDF</span>
            <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">JPG</span>
            <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">PNG</span>
            <span className="font-label-caps text-label-caps bg-surface-variant text-on-surface px-sm py-xs rounded-full shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff]">DOCX</span>
          </div>
        </div>
        
        {/* File List */}
        <div className="flex flex-col gap-sm">
          <h3 className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest">Attached Files</h3>
          
          {/* File Row 1 */}
          <div className="flex items-center justify-between shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff] rounded-lg p-sm bg-surface">
            <div className="flex items-center gap-sm">
              <div className="w-10 h-10 rounded-full bg-surface-variant shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] flex items-center justify-center text-primary">
                <span className="material-symbols-outlined">description</span>
              </div>
              <div className="flex flex-col">
                <span className="font-body-md text-on-surface truncate max-w-[200px]">medical_records_2023.pdf</span>
                <span className="font-label-caps text-label-caps text-on-surface-variant">2.4 MB</span>
              </div>
            </div>
            <button className="text-error p-xs rounded-full hover:bg-error-container transition-colors flex items-center justify-center">
              <span className="material-symbols-outlined">close</span>
            </button>
          </div>
          
          {/* File Row 2 */}
          <div className="flex items-center justify-between shadow-[5px_5px_10px_#e3ded1,-5px_-5px_10px_#ffffff] rounded-lg p-sm bg-surface">
            <div className="flex items-center gap-sm">
              <div className="w-10 h-10 rounded-full bg-surface-variant shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] flex items-center justify-center text-secondary">
                <span className="material-symbols-outlined">image</span>
              </div>
              <div className="flex flex-col">
                <span className="font-body-md text-on-surface truncate max-w-[200px]">injury_photo_01.jpg</span>
                <span className="font-label-caps text-label-caps text-on-surface-variant">1.1 MB</span>
              </div>
            </div>
            <button className="text-error p-xs rounded-full hover:bg-error-container transition-colors flex items-center justify-center">
              <span className="material-symbols-outlined">close</span>
            </button>
          </div>
        </div>
        
        {/* Note Input */}
        <div className="flex flex-col gap-xs">
          <label className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest pl-xs" htmlFor="note-input">Optional Note</label>
          <input 
            className="w-full bg-surface-dim border-none rounded-lg p-sm shadow-[inset_10px_10px_20px_#e3ded1,inset_-10px_-10px_20px_#ffffff] text-on-surface focus:ring-2 focus:ring-primary focus:outline-none font-body-md" 
            id="note-input" 
            placeholder="Add a note..." 
            type="text"
          />
        </div>
        
        {/* Action Button */}
        <button 
          className="w-full bg-primary-container text-on-primary-container font-h3 text-h3 py-sm rounded-full shadow-[10px_10px_20px_#e3ded1,-10px_-10px_20px_#ffffff] hover:opacity-90 active:shadow-[inset_4px_4px_8px_rgba(105,56,0,0.2)] transition-all flex items-center justify-center gap-sm mt-sm"
          onClick={onClose}
        >
          <span>Attach to Case</span>
          <span className="material-symbols-outlined">arrow_forward</span>
        </button>
      </div>
    </div>
  );
}
