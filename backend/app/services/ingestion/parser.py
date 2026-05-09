import os
import pymupdf4llm
from docling.document_converter import DocumentConverter
from pydantic import BaseModel
from typing import List, Optional, Tuple

class ParsedSection(BaseModel):
    heading: Optional[str] = None
    text: str
    page_range: Optional[Tuple[int, int]] = None

class ParsedDocument(BaseModel):
    sections: List[ParsedSection]

class DocumentParser:
    """
    Dispatcher based on file type:
    - PDF -> pymupdf4llm (preserves section headers, tables, layout)
    - HTML -> docling (cleans boilerplate, extracts main content)
    - DOCX -> docling or python-docx
    """
    def __init__(self):
        self.docling_converter = DocumentConverter()

    def parse(self, file_path: str, mime_type: str) -> ParsedDocument:
        if mime_type == "application/pdf" or file_path.endswith(".pdf"):
            return self._parse_pdf(file_path)
        else:
            return self._parse_docling(file_path)
            
    def _parse_pdf(self, file_path: str) -> ParsedDocument:
        # pymupdf4llm returns markdown
        md_text = pymupdf4llm.to_markdown(file_path)
        # Naive split by markdown headers for sections
        sections = []
        current_heading = None
        current_text = []
        
        for line in md_text.split("\n"):
            if line.startswith("#"):
                if current_text:
                    sections.append(ParsedSection(
                        heading=current_heading,
                        text="\n".join(current_text).strip()
                    ))
                current_heading = line.strip("# ")
                current_text = []
            else:
                current_text.append(line)
                
        if current_text or not sections:
            sections.append(ParsedSection(
                heading=current_heading,
                text="\n".join(current_text).strip()
            ))
            
        return ParsedDocument(sections=[s for s in sections if s.text])

    def _parse_docling(self, file_path: str) -> ParsedDocument:
        result = self.docling_converter.convert(file_path)
        # fallback single section
        md_text = result.document.export_to_markdown()
        return ParsedDocument(sections=[ParsedSection(text=md_text)])
