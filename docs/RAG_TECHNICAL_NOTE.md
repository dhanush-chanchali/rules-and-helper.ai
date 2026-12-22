# Technical note: chunking, retrieval and prompt design

**KLH Rules AI** answers questions from `KLH_Document.pdf` (28 pages). If the rules change, a new PDF can be uploaded; it gets its own index, and documents are never mixed.

## Reading and chunking

- **Structure from layout.** PyMuPDF gives the position, font and colour of all text. Section headings are orange and subsection headings are bold lines ending in a colon, so sections are detected exactly. Uploaded PDFs with another layout use general rules: text size, weight and numbering.
- **Chunks follow the rules.** Bullets and paragraphs are packed into chunks of up to 150 words that never cross a section. FAQs, glossary terms and malpractice clauses are one chunk each, so a penalty always stays with its clause, even across a page break. When a section is split, one bullet is repeated where it fits.
- **Why 150 words.** The embedding model reads at most 256 tokens. Larger chunks would be cut off and partly unsearchable.
- **Tables.** Each row is stored with its column names: `Letter Grade: A | Grade Point: 8 | Percentage of marks: 70 - 79`. Three tables are images, and OCR lost single-letter grades and the symbols μ and σ. A fourth has merged headers. These four were transcribed into a data file tied to the PDF's hash, and an automated test compares them with OCR.
- **Metadata.** Every chunk keeps its section, subsection, PDF page, printed page (PDF page + 1) and position on the page.

## Retrieval

1. The question is split into its parts, and each part is searched as well as the whole.
2. Each search combines meaning (`all-MiniLM-L6-v2` in ChromaDB) and keywords (BM25), merged by reciprocal rank fusion.
3. A cross-encoder (`ms-marco-MiniLM-L-6-v2`) scores the candidates. The parts take turns choosing passages, so none is crowded out.
4. The rest of a matched section is added, because exceptions often sit next to the rule. The LLM usually receives 6 to 8 passages.
5. If nothing passes the relevance threshold, the LLM is not called and the question is declined.

Misspelled words are matched to words in the document. Follow-up questions are rewritten as standalone questions, then searched again.

## Prompt design

- The LLM receives numbered passages and may use nothing else. The prompt contains no university rules.
- It first copies the exact lines that answer each part, then answers from them. The portal hides this evidence step. It fixed errors such as reading the wrong row of the grading table.
- If the passages lack the answer, it returns a fixed code, which the portal shows as "not in the regulations".
- It must answer every part, compare the student's numbers with the limits, separate rules from exceptions, and cite each statement. Temperature is 0.

## Checks after generation

- **Citations** are built from chunk metadata, not written by the LLM. Markers that match no passage are removed. A missing one is added only if a passage contains the sentence's main words and all its numbers.
- **Numbers and grades.** Every number must be in a cited passage or the question, or be a correct sum. Grade comparisons are tested against the grading table. A student's attendance is compared with the document's minimum in code, not by the model. A failed check triggers one rewrite, then a visible warning.
- **Conditions** that repeat the answer or are poorly supported by their passage are removed.
- **Dropped details.** If the answer leaves out parts of a rule the LLM quoted as evidence, the rule is added in the PDF's own words.
- **Evidence** opens on the real PDF page with the passage highlighted.

These checks do not catch every error: wrong reasoning over correct numbers can still pass. Measured results are in `EVALUATION_REPORT.md`.
