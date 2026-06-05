import os
import pdfplumber

def generate_diagnostic_image(pdf_path: str, output_image_path: str):
    """
    Draw bounding boxes around all words in the first page of the PDF.
    This helps visually identify the exact X/Y coordinates needed for extraction.
    """
    if not os.path.exists(pdf_path):
        print(f"Error: PDF not found at {pdf_path}")
        return

    print(f"Opening {pdf_path}...")
    with pdfplumber.open(pdf_path) as pdf:
        first_page = pdf.pages[0]
        
        # Get image of the page
        img = first_page.to_image(resolution=150)
        
        # Draw rectangles around all words to see exactly where pdfplumber detects them
        words = first_page.extract_words()
        print(f"Found {len(words)} words on the first page.")
        
        img.draw_rects(words, stroke="red", stroke_width=1)
        
        img.save(output_image_path)
        print(f"Diagnostic image saved to {output_image_path}")
        print("Use an image editor to hover over the boxes and find the (x0, top, x1, bottom) coordinates.")

if __name__ == "__main__":
    # Example usage: Replace with a real PDF path once downloaded
    SPOOL_DIR = os.path.join(os.path.dirname(__file__), "intake_spool")
    sample_pdf = os.path.join(SPOOL_DIR, "OH-2026-90001.pdf")
    output_png = os.path.join(SPOOL_DIR, "diagnostic_OH-2026-90001.png")
    
    # We create a dummy PDF file if it doesn't exist just so the script doesn't completely crash if run
    # but obviously it needs a real PDF to be useful.
    if not os.path.exists(sample_pdf):
        print(f"Place a sample OH-1 PDF at {sample_pdf} to run the diagnostic.")
    else:
        generate_diagnostic_image(sample_pdf, output_png)
