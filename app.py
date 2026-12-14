"""Notebook AI — Streamlit frontend. Run: streamlit run app.py"""
import os
import re
import streamlit as st
from core import (MAX_CHARS, MAX_SOURCES, TASKS, add_source, chunks, client_for,
                  generate, model_options, pasted_video, read_file, references, video_source)

st.set_page_config(page_title='Notebook AI | Research Studio', page_icon='📚', layout='wide')
st.markdown('''<style>
.block-container {max-width: 1500px; padding-top: 2rem;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
[data-testid="stMetric"] {padding: 12px; border: 1px solid rgba(128,128,128,.2); border-radius: 12px;}
</style>''', unsafe_allow_html=True)

for key, value in {'sources':[], 'messages':[], 'artifacts':{}, 'models':[], 'key_marker':'', 'generation':0}.items():
    if key not in st.session_state:
        st.session_state[key] = value
s = st.session_state


def secret_key():
    try:
        return str(st.secrets.get('GEMINI_API_KEY','') or os.getenv('GEMINI_API_KEY',''))
    except (FileNotFoundError, KeyError):
        return os.getenv('GEMINI_API_KEY','')


def safe_error(exc, key=''):
    # Do not display credentials or full API requests in errors.
    code = getattr(exc, 'code', None)
    if code == 404:
        return 'Model not available for this key. Refresh models and choose another Gemini model.'
    if code in (401,403):
        return 'Gemini access denied. Check the API key, project permissions and region.'
    if code == 429:
        return 'Gemini quota or rate limit reached. Try again later or check your project quota.'
    if code in (500,502,503,504):
        return 'Gemini service is temporarily unavailable. Try again.'
    if code == 400:
        return 'Gemini rejected this request. Check model compatibility, context size or video accessibility.'
    if isinstance(exc, ValueError) and not code:
        msg = str(exc)
        if key:
            msg = msg.replace(key,'[redacted]')
        return re.sub(r'AIza[\w-]+','[redacted]',msg)[:240]
    return f'{type(exc).__name__}: operation failed. Check the file, connection or model settings.'


def reset_outputs():
    s.messages = []
    s.artifacts = {}


def ingest(source):
    if add_source(s.sources, source):
        reset_outputs()
        st.success(f'Added {source.name}')
        if source.note:
            st.warning(source.note)
    else:
        st.info(f'Already added: {source.name}')


def display_answer(answer, passages):
    st.markdown(answer)
    refs, invalid = references(answer, passages)
    if invalid:
        st.warning('Unrecognized citation IDs: ' + ', '.join(invalid))
    if not refs:
        st.caption('No valid passage citations in this response. Verify the answer against the sources.')
    else:
        with st.expander(f'Inspect {len(refs)} cited passage(s)'):
            for p in refs:
                st.markdown(f"**{p['id']}** · {p['location']}")
                st.text(p['name'])
                if p['url']:
                    st.markdown(f"[Open original video]({p['url']})")
                st.text(p['text'])
                st.divider()


with st.sidebar:
    st.title('📚 Notebook AI')
    st.caption('SOURCE-GROUNDED RESEARCH STUDIO')
    notebook = st.text_input('Notebook name', 'My research notebook', max_chars=100)
    st.header('01 · Sources')
    files = st.file_uploader('Upload documents', type=['pdf','docx','txt','md'], accept_multiple_files=True,
                             key=f'files_{s.generation}', help='Text-based PDF, Word DOCX, TXT and Markdown. Max 20 MB per file.')
    if st.button('Add documents', use_container_width=True, disabled=not files):
        with st.spinner('Extracting text…'):
            for f in files:
                try:
                    ingest(read_file(f.name, f.getvalue()))
                except Exception as exc:
                    st.error(f'{f.name}: {safe_error(exc)}')
    url = st.text_input('YouTube video URL', placeholder='https://www.youtube.com/watch?v=…')
    with st.expander('Paste transcript instead (optional)'):
        manual = st.text_area('Transcript', height=150, max_chars=MAX_CHARS, help='Use the video’s Show transcript feature, if available.')
        if st.button('Add transcript', disabled=not (url.strip() and manual.strip()), use_container_width=True):
            try:
                ingest(pasted_video(url, manual))
            except Exception as exc:
                st.error(safe_error(exc))
    with st.expander('Gemini settings', expanded=not bool(secret_key())):
        server_key = secret_key()
        if server_key:
            st.caption('API key configured in server secrets. Requests may use the owner’s quota.')
        personal_key = st.text_input('Gemini API key' if not server_key else 'Optional personal API key', type='password', help='Never commit your key to GitHub.')
        api_key = personal_key.strip() or server_key.strip()
        # Key marker is a one-way hash; do not cache clients or keys globally.
        import hashlib
        marker = hashlib.sha256(api_key.encode()).hexdigest()
        if marker != s.key_marker:
            s.key_marker = marker
            s.models = []
            s.pop('chosen_model', None)
        if st.button('Discover / refresh models', disabled=not api_key, use_container_width=True):
            try:
                with st.spinner('Checking available Gemini models…'):
                    s.models = model_options(client_for(api_key))
                s.pop('chosen_model', None)
                if not s.models:
                    st.warning('No matching text models found. Enter a model ID manually.')
            except Exception as exc:
                st.error(safe_error(exc, api_key))
        if s.models:
            preferred = next((n for n in ['gemini-3.5-flash-lite','gemini-3.8-flash','gemini-3.5-flash'] if n in s.models), s.models[0])
            chosen = st.selectbox('Gemini model', s.models, index=s.models.index(preferred), key='chosen_model')
        else:
            chosen = st.text_input('Gemini model ID', 'gemini-3.5-flash-lite', help='Discover models above to see IDs supported by your key.')
        override = st.text_input('Override model ID (optional)', placeholder='e.g. gemini-3.8-flash')
        model = (override.strip() or chosen.strip()).removeprefix('models/')
        language = st.selectbox('Output language', ['English','Urdu','Arabic','Hindi','Pashto','French','Spanish'])
        if st.button('Test API connection', disabled=not (api_key and model), use_container_width=True):
            try:
                with st.spinner('Testing generation…'):
                    result = client_for(api_key).models.generate_content(model=model, contents='Reply with the word OK.', config={'max_output_tokens':256})
                    if not (result.text or '').strip():
                        raise ValueError('No text returned. Select another model.')
                st.success(f'Generation succeeded using {model}.')
            except Exception as exc:
                st.error(safe_error(exc, api_key))
    ready = bool(api_key and model)
    if st.button('Analyze YouTube video', disabled=not (ready and url.strip()), use_container_width=True):
        try:
            with st.spinner('Gemini is analyzing the public video…'):
                ingest(video_source(client_for(api_key), model, url))
        except Exception as exc:
            st.error(safe_error(exc, api_key))
            st.info('Try another video-capable model or paste the transcript above.')
    st.divider()
    st.header('02 · Source library')
    if not s.sources:
        st.caption('Your sources will appear here.')
    active = []
    for source in list(s.sources):
        c1, c2 = st.columns([5,1])
        if c1.checkbox(source.name, value=True, key='select_'+source.uid, help=f'{source.kind} · {source.size:,} characters'):
            active.append(source)
        if c2.button('×', key='remove_'+source.uid, help='Remove source'):
            s.sources = [x for x in s.sources if x.uid != source.uid]
            reset_outputs()
            st.rerun()
        if source.note:
            st.caption(source.note)
    if st.button('Clear notebook', disabled=not s.sources, use_container_width=True):
        for source in s.sources:
            s.pop('select_'+source.uid, None)
        s.sources = []
        reset_outputs()
        s.generation += 1
        st.rerun()
    st.caption('Sources and outputs live in this browser session, not a permanent database.')

passages = chunks(active)
selection = tuple(x.uid for x in active)
if s.get('selection') != selection:
    reset_outputs()
    s.selection = selection

st.title(notebook.strip() or 'My research notebook')
st.caption('Read, connect and understand your own sources with Gemini.')
a,b,c = st.columns(3)
a.metric('Sources selected', f'{len(active)} / {len(s.sources)}')
b.metric('Evidence passages', len(passages))
c.metric('Notebook text', f'{sum(x.size for x in s.sources):,} / {MAX_CHARS:,}')
if not ready:
    st.info('Set a Gemini API key in the sidebar to enable AI generation. You can upload and inspect sources without a key.')
if not passages:
    st.info('Add a PDF, DOCX, TXT file or public YouTube video, then ask a question or create a study resource.')
chat, studio, library = st.tabs(['💬 Ask your sources', '✨ Study studio', '📖 Evidence library'])

with chat:
    st.subheader('Research chat')
    st.caption('Answers are restricted to selected sources. Inspect cited passages to verify AI claims.')
    if st.button('Clear chat', disabled=not s.messages):
        s.messages = []
        st.rerun()
    for message in s.messages:
        with st.chat_message(message['role']):
            if message['role'] == 'assistant':
                display_answer(message['content'], passages)
            else:
                st.write(message['content'])
    question = st.chat_input('Ask a question about your sources…', disabled=not (ready and passages), max_chars=4000)
    if question and question.strip():
        history = [{'role':m['role'], 'content':m['content'][:8000]} for m in s.messages[-8:]]
        s.messages.append({'role':'user','content':question})
        with st.chat_message('user'):
            st.write(question)
        with st.chat_message('assistant'):
            try:
                with st.spinner('Reading selected evidence…'):
                    answer = generate(client_for(api_key), model, passages, question, language, history)
                s.messages.append({'role':'assistant','content':answer})
                display_answer(answer, passages)
            except Exception as exc:
                st.error(safe_error(exc, api_key))
                s.messages.pop()
    if s.messages:
        export = '\n\n'.join(f"## {m['role'].title()}\n\n{m['content']}" for m in s.messages)
        export += '\n\n## Evidence index\n' + '\n'.join(f"- [{p['id']}] {p['name']} — {p['location']} {p['url']}" for p in passages)
        st.download_button('Download chat (.md)', export, 'research-chat.md', 'text/markdown')

with studio:
    st.subheader('Create study resources')
    st.caption('Generate reusable resources from the same selected evidence.')
    task_name = st.selectbox('Resource type', list(TASKS))
    focus = st.text_input('Optional focus / instructions', placeholder='e.g. Focus on chapter 2 or prepare for a viva', max_chars=1000)
    if st.button('Generate resource', type='primary', disabled=not (ready and passages)):
        try:
            with st.spinner(f'Creating {task_name.lower()}…'):
                task = TASKS[task_name] + ('\nUser focus: '+focus if focus.strip() else '')
                answer = generate(client_for(api_key), model, passages, task, language)
            s.artifacts[task_name] = answer
        except Exception as exc:
            st.error(safe_error(exc, api_key))
    if s.artifacts:
        selected = st.selectbox('Saved resources', list(s.artifacts), index=list(s.artifacts).index(task_name) if task_name in s.artifacts else 0)
        answer = s.artifacts[selected]
        display_answer(answer, passages)
        export = answer + '\n\n## Evidence index\n' + '\n'.join(f"- [{p['id']}] {p['name']} — {p['location']} {p['url']}" for p in passages)
        st.download_button('Download resource (.md)', export, selected.lower().replace(' ','-')+'.md', 'text/markdown')

with library:
    st.subheader('Inspect your sources')
    if passages:
        q = st.text_input('Find text in evidence', placeholder='Search a keyword')
        filtered = [p for p in passages if not q or q.casefold() in (p['text']+' '+p['name']).casefold()]
        st.caption(f'{len(filtered)} matching passages. Showing up to 100 at a time.')
        page = st.number_input('Evidence page', min_value=1, max_value=max(1,(len(filtered)+99)//100), value=1, step=1, key='evidence_page_'+str(len(filtered)))
        for p in filtered[(page-1)*100:page*100]:
            with st.expander(f"{p['id']} · {p['name']} · {p['location']}"):
                if p['url']:
                    st.markdown(f"[Original video]({p['url']})")
                st.text(p['text'])
    else:
        st.caption('Add and select sources to inspect their extracted text.')

st.divider()
st.caption(f'Notebook AI · Python + Streamlit + Gemini · Up to {MAX_SOURCES} sources · AI outputs may be inaccurate. Documents are sent to Google when you generate content; do not upload confidential material without permission.')
