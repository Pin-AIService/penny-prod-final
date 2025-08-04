from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uuid
import os
import json
import logging
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
import asyncio
from pathlib import Path
import shutil

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="PowerPoint Generation API", version="1.0.0")

# Data models
class SlideData(BaseModel):
    type: str = "content"  # title, content, two_column, image_content
    title: str
    content: str = ""
    bulletPoints: List[str] = []
    notes: str = ""
    layout: str = "content"

class PresentationMetadata(BaseModel):
    author: str = "AI Generated"
    created: str
    language: str = "en"

class PresentationStructure(BaseModel):
    title: str
    subtitle: str = ""
    slides: List[SlideData]
    theme: str = "professional"
    metadata: PresentationMetadata

class GenerationConfig(BaseModel):
    template: str = "professional"
    style: str = "corporate"
    includeImages: bool = False
    language: str = "en"

class PresentationRequest(BaseModel):
    presentation: PresentationStructure
    config: GenerationConfig
    requestId: str

class PresentationResponse(BaseModel):
    success: bool
    download_url: str = ""
    file_id: str = ""
    file_name: str = ""
    slide_count: int = 0
    request_id: str = ""
    error: str = ""

# Configuration
UPLOAD_DIR = Path("generated_presentations")
UPLOAD_DIR.mkdir(exist_ok=True)
BASE_URL = "http://10.52.0.3:8000"

# Template configurations
TEMPLATES = {
    "professional": {
        "background_color": RGBColor(255, 255, 255),
        "title_color": RGBColor(44, 62, 80),
        "text_color": RGBColor(52, 73, 94),
        "accent_color": RGBColor(52, 152, 219),
        "font_name": "Calibri"
    },
    "modern": {
        "background_color": RGBColor(248, 249, 250),
        "title_color": RGBColor(33, 37, 41),
        "text_color": RGBColor(73, 80, 87),
        "accent_color": RGBColor(0, 123, 255),
        "font_name": "Segoe UI"
    },
    "creative": {
        "background_color": RGBColor(255, 255, 255),
        "title_color": RGBColor(156, 39, 176),
        "text_color": RGBColor(97, 97, 97),
        "accent_color": RGBColor(255, 193, 7),
        "font_name": "Arial"
    },
    "dark": {
        "background_color": RGBColor(33, 37, 41),
        "title_color": RGBColor(255, 255, 255),
        "text_color": RGBColor(248, 249, 250),
        "accent_color": RGBColor(0, 255, 127),
        "font_name": "Calibri"
    }
}

class PowerPointGenerator:
    def __init__(self, template_name: str = "professional"):
        self.template = TEMPLATES.get(template_name, TEMPLATES["professional"])
        self.prs = Presentation()
        self.setup_slide_layouts()
    
    def setup_slide_layouts(self):
        """Setup custom slide layouts"""
        # We'll use the built-in layouts and customize them
        self.title_layout = self.prs.slide_layouts[0]  # Title slide
        self.content_layout = self.prs.slide_layouts[1]  # Title and content
        self.two_column_layout = self.prs.slide_layouts[3]  # Two column
        self.blank_layout = self.prs.slide_layouts[6]  # Blank
    
    def create_title_slide(self, slide_data: SlideData):
        """Create title slide"""
        slide = self.prs.slides.add_slide(self.title_layout)
        
        title = slide.shapes.title
        title.text = slide_data.title
        self.format_text(title, is_title=True)
        
        if slide.placeholders.length > 1:
            subtitle = slide.placeholders[1]
            subtitle.text = slide_data.content
            self.format_text(subtitle, is_subtitle=True)
    
    def create_content_slide(self, slide_data: SlideData):
        """Create content slide with bullet points"""
        slide = self.prs.slides.add_slide(self.content_layout)
        
        title = slide.shapes.title
        title.text = slide_data.title
        self.format_text(title, is_title=True)
        
        content = slide.placeholders[1]
        text_frame = content.text_frame
        text_frame.clear()
        
        if slide_data.bulletPoints:
            for i, bullet in enumerate(slide_data.bulletPoints):
                p = text_frame.paragraphs[0] if i == 0 else text_frame.add_paragraph()
                p.text = bullet
                p.level = 0
                self.format_paragraph(p)
        else:
            p = text_frame.paragraphs[0]
            p.text = slide_data.content
            self.format_paragraph(p)
    
    def create_two_column_slide(self, slide_data: SlideData):
        """Create two column slide"""
        slide = self.prs.slides.add_slide(self.two_column_layout)
        
        title = slide.shapes.title
        title.text = slide_data.title
        self.format_text(title, is_title=True)
        
        # Split content for two columns
        content_parts = slide_data.content.split('\n\n') if '\n\n' in slide_data.content else [slide_data.content]
        
        if len(content_parts) >= 2:
            left_content = slide.placeholders[1]
            right_content = slide.placeholders[2]
            
            left_content.text = content_parts[0]
            right_content.text = content_parts[1]
            
            self.format_text(left_content)
            self.format_text(right_content)
    
    def format_text(self, shape, is_title=False, is_subtitle=False):
        """Format text with template styles"""
        if not hasattr(shape, 'text_frame'):
            return
            
        text_frame = shape.text_frame
        
        for paragraph in text_frame.paragraphs:
            self.format_paragraph(paragraph, is_title, is_subtitle)
    
    def format_paragraph(self, paragraph, is_title=False, is_subtitle=False):
        """Format paragraph with template styles"""
        font = paragraph.font
        font.name = self.template["font_name"]
        
        if is_title:
            font.size = Pt(44)
            font.color.rgb = self.template["title_color"]
            font.bold = True
            paragraph.alignment = PP_ALIGN.CENTER
        elif is_subtitle:
            font.size = Pt(24)
            font.color.rgb = self.template["text_color"]
            paragraph.alignment = PP_ALIGN.CENTER
        else:
            font.size = Pt(18)
            font.color.rgb = self.template["text_color"]
            paragraph.alignment = PP_ALIGN.LEFT
    
    def add_slide(self, slide_data: SlideData):
        """Add slide based on type"""
        if slide_data.type == "title":
            self.create_title_slide(slide_data)
        elif slide_data.type == "two_column":
            self.create_two_column_slide(slide_data)
        else:
            self.create_content_slide(slide_data)
    
    def save_presentation(self, filename: str):
        """Save presentation to file"""
        filepath = UPLOAD_DIR / filename
        self.prs.save(str(filepath))
        return filepath

# Storage for tracking generation status
generation_status = {}

async def generate_presentation_async(request: PresentationRequest):
    """Generate presentation asynchronously"""
    try:
        # Update status
        generation_status[request.requestId] = {"status": "processing", "progress": 0}
        
        # Create generator
        generator = PowerPointGenerator(request.config.template)
        
        # Add slides
        total_slides = len(request.presentation.slides)
        for i, slide_data in enumerate(request.presentation.slides):
            generator.add_slide(slide_data)
            
            # Update progress
            progress = int((i + 1) / total_slides * 100)
            generation_status[request.requestId]["progress"] = progress
            
            # Small delay to prevent overwhelming
            await asyncio.sleep(0.1)
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"presentation_{timestamp}_{request.requestId[:8]}.pptx"
        
        # Save presentation
        filepath = generator.save_presentation(filename)
        
        # Update status
        generation_status[request.requestId] = {
            "status": "completed",
            "progress": 100,
            "filename": filename,
            "filepath": str(filepath)
        }
        
        logger.info(f"Presentation generated successfully: {filename}")
        
    except Exception as e:
        logger.error(f"Error generating presentation: {str(e)}")
        generation_status[request.requestId] = {
            "status": "error",
            "error": str(e)
        }

@app.post("/api/generate-presentation", response_model=PresentationResponse)
async def generate_presentation(request: PresentationRequest, background_tasks: BackgroundTasks):
    """Generate PowerPoint presentation"""
    try:
        # Validate request
        if not request.presentation.slides:
            raise HTTPException(status_code=400, detail="No slides provided")
        
        # Start background generation
        background_tasks.add_task(generate_presentation_async, request)
        
        # Return immediate response
        return PresentationResponse(
            success=True,
            download_url=f"{BASE_URL}/api/download/{request.requestId}",
            file_id=request.requestId,
            file_name=f"presentation_{request.requestId[:8]}.pptx",
            slide_count=len(request.presentation.slides),
            request_id=request.requestId
        )
        
    except Exception as e:
        logger.error(f"Error in generate_presentation: {str(e)}")
        return PresentationResponse(
            success=False,
            error=str(e)
        )

@app.get("/api/status/{request_id}")
async def get_generation_status(request_id: str):
    """Get generation status"""
    status = generation_status.get(request_id, {"status": "not_found"})
    return status

@app.get("/api/download/{request_id}")
async def download_presentation(request_id: str):
    """Download generated presentation"""
    status = generation_status.get(request_id)
    
    if not status or status["status"] != "completed":
        raise HTTPException(status_code=404, detail="Presentation not found or not ready")
    
    filepath = Path(status["filepath"])
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=str(filepath),
        filename=status["filename"],
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation"
    )

@app.get("/api/templates")
async def get_templates():
    """Get available templates"""
    return {
        "templates": list(TEMPLATES.keys()),
        "default": "professional"
    }

@app.delete("/api/cleanup/{request_id}")
async def cleanup_files(request_id: str):
    """Clean up generated files"""
    try:
        status = generation_status.get(request_id)
        if status and "filepath" in status:
            filepath = Path(status["filepath"])
            if filepath.exists():
                filepath.unlink()
        
        # Remove from status tracking
        if request_id in generation_status:
            del generation_status[request_id]
        
        return {"message": "Files cleaned up successfully"}
    except Exception as e:
        logger.error(f"Error cleaning up files: {str(e)}")
        raise HTTPException(status_code=500, detail="Cleanup failed")

@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "message": "PowerPoint Generation API",
        "version": "1.0.0",
        "endpoints": {
            "generate": "/api/generate-presentation",
            "status": "/api/status/{request_id}",
            "download": "/api/download/{request_id}",
            "templates": "/api/templates",
            "cleanup": "/api/cleanup/{request_id}"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)