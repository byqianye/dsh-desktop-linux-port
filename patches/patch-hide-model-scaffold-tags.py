#!/usr/bin/env python3
"""Reapply the local scaffold-tag filter to the DSH 0.3.0 chat bundle.

The profile-owned patch targets the pre-0.3 flat bundle. DSH 0.3.0 moved
these functions within the generated chat client, so this adapter matches the
release's semantic sites rather than weakening the profile patch's drift gate.
"""
from __future__ import annotations

import sys
from pathlib import Path

MARKER_TEMPLATE = "/* dsh-hide-model-scaffold-tags: __DSH_VERSION__ */"

HELPERS = r'''/* dsh-hide-model-scaffold-tags: __DSH_VERSION__ */
const SCAFFOLD_ENVELOPE=/<analysis\b[^>]*>[\s\S]*?<\/analysis\s*>|<summary\b[^>]*>[\s\S]*?<\/summary\s*>(?=\s*$)/giu;
const LEADING_SCRATCHPAD=/^\s*<analysis\b/iu;
function fenceRanges(text){const ranges=[];const opens=/^[ \t]{0,3}(`{3,}|~{3,})/u;const closes=/^[ \t]{0,3}(`{3,}|~{3,})[ \t]*$/u;let from=-1;let fence="";let offset=0;while(offset<=text.length){const lineEnd=text.indexOf("\n",offset);const end=lineEnd<0?text.length:lineEnd;const line=text.slice(offset,end);const open=opens.exec(line);if(from<0){if(open!==null){from=offset;fence=open[1][0]}}else{const close=closes.exec(line);if(close!==null&&close[1][0]===fence){ranges.push([from,end]);from=-1}}offset=end+1}if(from>=0)ranges.push([from,text.length]);return ranges}
function stripScaffolding(text){const ranges=fenceRanges(text);if(ranges.length===0)return text.replace(SCAFFOLD_ENVELOPE,"");let out="";let last=0;for(const [from,to] of ranges){out+=text.slice(last,from).replace(SCAFFOLD_ENVELOPE,"")+text.slice(from,to);last=to}return out+text.slice(last).replace(SCAFFOLD_ENVELOPE,"")}
function withoutScaffolding(text){if(!text.includes("<analysis")&&!text.includes("<summary"))return text;const stripped=stripScaffolding(text).replace(/^(?:[ \t]*\n)+/u,"");if(!LEADING_SCRATCHPAD.test(stripped))return stripped.trim()===""?"":stripped;const open=stripped.search(/<analysis\b/iu);const head=open<0?"":stripped.slice(0,open);return head.trim()===""?"":head}
'''

HAS_ASSISTANT_REPLY_OLD = (
    'function hasAssistantReplyContent(blocks){return blocks.some(block=>{'
    'if(block.kind===`reasoning`||block.kind===`tool-call`)return false;'
    'if(block.kind===`text`)return block.text.trim()!==``;return true})}'
)
HAS_ASSISTANT_REPLY_NEW = HAS_ASSISTANT_REPLY_OLD.replace(
    'return block.text.trim()!==``;', 'return withoutScaffolding(block.text).trim()!==``;'
)

BLOCK_VISIBLE_OLD = (
    'function blockIsVisible(block){if(block===void 0||block.kind===`tool-call`)return false;'
    'if(block.kind===`text`||block.kind===`reasoning`)return block.text.trim()!==``;return true}'
)
BLOCK_VISIBLE_NEW = (
    'function blockIsVisible(block){if(block===void 0||block.kind===`tool-call`)return false;'
    'if(block.kind===`text`)return withoutScaffolding(block.text).trim()!==``;'
    'if(block.kind===`reasoning`)return block.text.trim()!==``;return true}'
)

MARKDOWN_OLD = (
    'case`text`:rendered.push((0,react_jsx_runtime.jsx)('
    '_deepseek_ai_dsh_client_ui_primitives_client.MarkdownText,{text:block.text,streaming,labels,'
    'fileMentions:mentions,pathImages,textInteractionSource},i));break;case`reasoning`'
)
MARKDOWN_NEW = (
    'case`text`:{const visible=withoutScaffolding(block.text);if(visible===``)break;'
    'rendered.push((0,react_jsx_runtime.jsx)('
    '_deepseek_ai_dsh_client_ui_primitives_client.MarkdownText,{text:visible,streaming,labels,'
    'fileMentions:mentions,pathImages,textInteractionSource},i));break}case`reasoning`'
)

ASSISTANT_TEXT_OLD = (
    'function assistantText(blocks){return blocks.flatMap(block=>'
    'block.kind===`text`?[block.text]:[]).join(``)}'
)
ASSISTANT_TEXT_NEW = ASSISTANT_TEXT_OLD.replace('[block.text]', '[withoutScaffolding(block.text)]')

REPLACEMENTS = (
    (HAS_ASSISTANT_REPLY_OLD, HAS_ASSISTANT_REPLY_NEW, 'assistant reply visibility'),
    (BLOCK_VISIBLE_OLD, BLOCK_VISIBLE_NEW, 'streaming block visibility'),
    (MARKDOWN_OLD, MARKDOWN_NEW, 'rendered assistant text'),
    (ASSISTANT_TEXT_OLD, ASSISTANT_TEXT_NEW, 'assistant transcript text'),
)


def apply_text(source: str, version: str = '0.3.0-rc.3') -> tuple[str, bool]:
    if not version.startswith('0.3.0'):
        raise ValueError(f'unsupported chat bundle version: {version}')
    marker = MARKER_TEMPLATE.replace('__DSH_VERSION__', version)
    helpers = HELPERS.replace('__DSH_VERSION__', version)
    if marker in source:
        if all(new in source for _, new, _ in REPLACEMENTS):
            return source, False
        raise ValueError('scaffold adapter marker exists but one or more patched anchors are missing')
    if 'withoutScaffolding' in source or 'SCAFFOLD_ENVELOPE' in source:
        raise ValueError('partial scaffold adaptation detected; refusing to guess')

    counts = [(source.count(old), label) for old, _, label in REPLACEMENTS]
    missing = [f'{label} ({count} matches; expected 1)' for count, label in counts if count != 1]
    if missing:
        raise ValueError(f'{version} chat bundle anchor drift: ' + ', '.join(missing))

    updated = source
    for old, new, _ in REPLACEMENTS:
        updated = updated.replace(old, new, 1)
    if updated.count(HAS_ASSISTANT_REPLY_NEW) != 1:
        raise ValueError('updated assistant visibility check did not verify')
    updated = updated.replace(HAS_ASSISTANT_REPLY_NEW, helpers + HAS_ASSISTANT_REPLY_NEW, 1)
    return updated, True


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(f'Usage: {Path(sys.argv[0]).name} <dsh-client-ui-chat/lib/client.js> [desktop-version]', file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f'chat client bundle not found: {path}', file=sys.stderr)
        return 1
    source = path.read_text(encoding='utf-8')
    version = sys.argv[2] if len(sys.argv) == 3 else '0.3.0-rc.3'
    try:
        updated, changed = apply_text(source, version)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    if changed:
        path.write_text(updated, encoding='utf-8')
        print(f'applied: DSH {version} scaffold-tag adapter')
    else:
        print(f'already present: DSH {version} scaffold-tag adapter')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
