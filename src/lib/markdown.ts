import { marked } from "marked";

export function renderMarkdown(md: string): string {
  const html = marked.parse(md, { gfm: true, breaks: false });
  return html as string;
}
