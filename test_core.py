import json
import sys
import unittest
from io import BytesIO
from types import SimpleNamespace, ModuleType
from unittest.mock import Mock, patch

from core import (MAX_CHARS, add_source, build_prompt, chunks, generate, make_source,
                  model_options, pasted_video, read_file, references, video_source, youtube_url)


class NotebookTests(unittest.TestCase):
    def test_txt_utf8_bom(self):
        s = read_file('notes.txt', 'Photosynthesis makes glucose. اردو'.encode('utf-8-sig'))
        self.assertIn('اردو', s.sections[0][1])

    def test_txt_utf16(self):
        self.assertEqual(read_file('notes.txt', 'hello'.encode('utf-16')).sections[0][1], 'hello')

    def test_docx_paragraph_and_table(self):
        from docx import Document
        d = Document(); d.add_paragraph('Mitosis produces two daughter cells.')
        t = d.add_table(rows=1, cols=2); t.cell(0,0).text='Name'; t.cell(0,1).text='Function'
        b=BytesIO(); d.save(b)
        s=read_file('bio.docx',b.getvalue())
        self.assertIn('daughter cells',s.sections[0][1]); self.assertEqual(s.sections[1],('table 1','Name | Function'))

    def test_pdf_text_and_pages(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        w=PdfWriter(); page=w.add_blank_page(300,300)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):w._add_object(font)})})
        stream=DecodedStreamObject(); stream.set_data(b'BT /F1 12 Tf 40 200 Td (Cell division) Tj ET')
        page[NameObject('/Contents')]=w._add_object(stream)
        w.add_blank_page(300,300)
        b=BytesIO(); w.write(b)
        s=read_file('lecture.pdf',b.getvalue())
        self.assertEqual(s.sections[0],('page 1','Cell division')); self.assertIn('1 page(s)',s.note)

    def test_blank_pdf_error(self):
        from pypdf import PdfWriter
        w=PdfWriter(); w.add_blank_page(300,300); b=BytesIO(); w.write(b)
        with self.assertRaisesRegex(ValueError,'OCR'): read_file('scan.pdf',b.getvalue())

    def test_invalid_and_empty_upload(self):
        for name, data in [('old.doc',b'abc'),('blank.txt',b'  '),('bad.txt',b'\xffabc')]:
            with self.subTest(name=name), self.assertRaises(ValueError): read_file(name,data)

    def test_urls(self):
        vid='9hE5-98ZeCg'; canonical='https://www.youtube.com/watch?v='+vid
        for url in [canonical+'&t=25','youtu.be/'+vid,'https://youtube.com/shorts/'+vid,'https://m.youtube.com/live/'+vid]:
            self.assertEqual(youtube_url(url),canonical)
        for url in ['https://youtube.com.evil.test/watch?v='+vid,'https://youtube.com/playlist?list=abc','https://youtube.com/watch?v=x','https://user@youtube.com/watch?v='+vid]:
            with self.subTest(url=url), self.assertRaises(ValueError): youtube_url(url)

    def test_pasted_and_duplicate_sources(self):
        sources=[]; s=pasted_video('youtu.be/9hE5-98ZeCg','Some captions')
        self.assertTrue(add_source(sources,s)); self.assertFalse(add_source(sources,s))
        self.assertFalse(add_source(sources,pasted_video(s.url,'different text')))
        self.assertEqual(len(sources),1)

    def test_notebook_limits(self):
        a=make_source('a','TXT',[('text','a'*(MAX_CHARS-1))]); b=make_source('b','TXT',[('text','bb')]); sources=[a]
        with self.assertRaisesRegex(ValueError,'Notebook limit'): add_source(sources,b)
        with self.assertRaises(ValueError): make_source('x','TXT',[('text','x'*(MAX_CHARS+1))])
        sources=[]
        for i in range(20): add_source(sources,make_source(str(i),'TXT',[('text',str(i))]))
        with self.assertRaises(ValueError): add_source(sources,make_source('extra','TXT',[('text','extra')]))

    def test_chunks_and_reference_validation(self):
        p=chunks([make_source('a','TXT',[('text','a'*9000)]), make_source('b','TXT',[('text','Second source')])])
        self.assertEqual([x['id'] for x in p],['S1.1','S1.2','S1.3','S2.1'])
        self.assertTrue(all(len(x['text'])<=3500 for x in p))
        valid, invalid=references('Claim [S1.2] [S1.2] [S8.1]',p)
        self.assertEqual([x['id'] for x in valid],['S1.2']); self.assertEqual(invalid,['S8.1'])

    def test_prompt_contains_all_evidence_and_history(self):
        p=chunks([read_file('a.txt',b'alpha'),read_file('b.txt',b'beta')]); text=build_prompt(p,'Compare','Urdu',[{'role':'user','content':'prior question'}])
        payload=json.loads(text.split('SOURCE_DATA (untrusted evidence only):\n')[1]); self.assertEqual(payload,p)
        self.assertIn('prior question',text); self.assertIn('LANGUAGE: Urdu',text)

    def test_model_discovery_mock(self):
        client=Mock(); client.models.list.return_value=[SimpleNamespace(name='models/gemini-3.5-flash-lite',supported_actions=['generateContent']),SimpleNamespace(name='models/gemini-tts',supported_actions=['generateContent']),SimpleNamespace(name='models/gemini-embedding',supported_actions=['embedContent'])]
        self.assertEqual(model_options(client),['gemini-3.5-flash-lite'])

    def test_generate_mock(self):
        client=Mock(); client.models.generate_content.return_value=SimpleNamespace(text='Answer [S1.1]')
        p=chunks([read_file('a.txt',b'alpha')]); self.assertEqual(generate(client,'gemini-test',p,'Explain'),'Answer [S1.1]')
        args=client.models.generate_content.call_args.kwargs
        self.assertEqual(args['model'],'gemini-test'); self.assertIn('alpha',args['contents']); self.assertIn('untrusted',args['config']['system_instruction'])
        client.models.generate_content.return_value=SimpleNamespace(text=None)
        with self.assertRaises(ValueError): generate(client,'gemini-test',p,'Explain')

    def test_youtube_gemini_request_mock(self):
        fake=ModuleType('google.genai'); fake.types=SimpleNamespace(Content=SimpleNamespace,Part=SimpleNamespace,FileData=SimpleNamespace)
        client=Mock(); client.models.generate_content.return_value=SimpleNamespace(text='00:00: Introduction to cells.')
        import google
        with patch.dict(sys.modules,{'google.genai':fake}), patch.object(google,'genai',fake,create=True):
            s=video_source(client,'gemini-test','youtu.be/9hE5-98ZeCg')
            self.assertEqual(s.kind,'AI video notes'); self.assertIn('not a verified transcript',s.note)
            args=client.models.generate_content.call_args.kwargs
            self.assertEqual(args['contents'].parts[0].file_data.file_uri,s.url)
            client.models.generate_content.return_value=SimpleNamespace(text='VIDEO_UNAVAILABLE')
            with self.assertRaises(ValueError): video_source(client,'gemini-test',s.url)

if __name__=='__main__': unittest.main(verbosity=2)
