"""
CV Parser - Trích xuất và phân tích nội dung CV từ file PDF/DOCX.

Không phụ thuộc vào mẫu CV cố định.
Không tự suy diễn thông tin không xuất hiện trong CV.
"""
import re


def extract_text_from_pdf(file_path):
    """Trích xuất text từ file PDF bằng PyMuPDF."""
    import fitz
    doc = fitz.open(file_path)
    text_parts = []
    for page in doc:
        text_parts.append(page.get_text())
    doc.close()
    return "\n".join(text_parts).strip()


def extract_text_from_docx(file_path):
    """Trích xuất text từ file DOCX bằng python-docx."""
    from docx import Document
    doc = Document(file_path)
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n".join(paragraphs).strip()


def extract_text(file_path, file_type):
    """Trích xuất text từ file dựa trên loại file."""
    if file_type == 'pdf':
        return extract_text_from_pdf(file_path)
    elif file_type == 'docx':
        return extract_text_from_docx(file_path)
    else:
        raise ValueError(f"Không hỗ trợ định dạng: {file_type}")


# ---------- Các pattern để tìm thông tin ----------
SECTION_PATTERNS = {
    'skills': [
        r'kỹ\s*năng', r'skills?', r'technical\s*skills?', r'chuyên\s*môn', r'năng\s*lực',
    ],
    'education': [
        r'học\s*vấn', r'education', r'trình\s*độ', r'bằng\s*cấp', r'đào\s*tạo', r'training',
    ],
    'experience': [
        r'kinh\s*nghiệm', r'experience', r'quá\s*trình\s*làm\s*việc', r'work\s*history',
    ],
    'projects': [
        r'dự\s*án', r'projects?', r'đề\s*tài',
    ],
    'certificates': [
        r'chứng\s*chỉ', r'certificates?', r'certifications?', r'giấy\s*phép', r'bằng',
    ],
}

NAME_PATTERNS = [
    r'(?:họ\s*(?:và\s*)?tên|full\s*name|name)\s*[:\-]?\s*(.+)',
    r'^([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,5})\s*$',
]


def parse_cv(text):
    """
    Phân tích CV text thành các phần.
    Chỉ trích xuất thông tin thực sự có trong CV, không suy diễn.
    """
    result = {
        'full_name': '',
        'skills': '',
        'education': '',
        'experience': '',
        'projects': '',
        'certificates': '',
    }

    if not text or not text.strip():
        return result

    lines = text.strip().split('\n')

    # Tìm tên trong vài dòng đầu
    for line in lines[:10]:
        line_clean = line.strip()
        if not line_clean:
            continue
        for pattern in NAME_PATTERNS:
            m = re.search(pattern, line_clean, flags=re.IGNORECASE)
            if m:
                name = m.group(1).strip() if m.lastindex else line_clean
                words = name.split()
                if 2 <= len(words) <= 6:
                    result['full_name'] = name
                    break
        if result['full_name']:
            break

    # Tìm các section dựa trên tiêu đề
    sections = _split_sections(text)
    for section_name, content in sections.items():
        if section_name in result:
            result[section_name] = content.strip()

    return result


def _split_sections(text):
    """Chia CV thành các section dựa trên tiêu đề."""
    lines = text.split('\n')
    sections = {}
    current_section = None
    current_content = []

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            if current_section:
                current_content.append('')
            continue

        # Kiểm tra xem dòng này có phải tiêu đề section không
        matched_section = None
        for section_name, patterns in SECTION_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, line_stripped, flags=re.IGNORECASE):
                    if len(line_stripped) < 80:
                        matched_section = section_name
                        break
            if matched_section:
                break

        if matched_section:
            if current_section and current_content:
                sections[current_section] = '\n'.join(current_content).strip()
            current_section = matched_section
            current_content = []
            
            # Xóa từ khóa section khỏi dòng nếu có phần còn lại
            all_patterns = [p for patterns in SECTION_PATTERNS.values() for p in patterns]
            combined_pattern = r'|'.join(all_patterns)
            rest = re.sub(combined_pattern, '', line_stripped, flags=re.IGNORECASE).strip(':- \t')
            if rest:
                current_content.append(rest)
        elif current_section:
            current_content.append(line_stripped)

    if current_section and current_content:
        sections[current_section] = '\n'.join(current_content).strip()

    return sections


def build_cv_text(parsed):
    """Ghép thông tin đã phân tích thành văn bản chuẩn hóa cho embedding."""
    parts = []
    if parsed.get('full_name'):
        parts.append(f"Ứng viên: {parsed['full_name']}")
    if parsed.get('skills'):
        parts.append(f"Kỹ năng: {parsed['skills']}")
    if parsed.get('education'):
        parts.append(f"Học vấn: {parsed['education']}")
    if parsed.get('experience'):
        parts.append(f"Kinh nghiệm: {parsed['experience']}")
    if parsed.get('projects'):
        parts.append(f"Dự án: {parsed['projects']}")
    if parsed.get('certificates'):
        parts.append(f"Chứng chỉ: {parsed['certificates']}")
    return ". ".join(parts) if parts else ""
