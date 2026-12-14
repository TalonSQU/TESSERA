import copy, io, json, os, struct, tempfile, unittest, warnings, zipfile, zlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import asset_pack as a

def chunk(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
def png(raw=b'\0\x12\x34\x56',w=1,h=1,extra=b'', compressed=None):
    return a.SIGNATURE+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+extra+chunk(b'IDAT',zlib.compress(raw) if compressed is None else compressed)+chunk(b'IEND',b'')
class Tests(unittest.TestCase):
    def setUp(self):
        self.s={'schema_version':1,'project':'test','source_fingerprint':'a'*64,'variants':[{'id':'one','category':'screen','theme':'dark','state':'default','width':1,'height':1}]};self.p={'images/one.png':png()};self.b=a.build(self.s,self.p)
    def reject(self,fn):
        with self.assertRaises(a.PackError):fn()
    def files(self):
        with zipfile.ZipFile(io.BytesIO(self.b)) as z:return {n:z.read(n) for n in z.namelist()}
    def mutate(self,n,b):
        f=self.files();f[n]=b; m=json.loads(f['manifest.json']);
        for r in m['files']:
            if r['path']==n:r.update(bytes=len(b),sha256=a.sha(b))
        f['manifest.json']=a.enc(m);return a.canonical_zip(f)
    def test_roundtrip(self):
        r=a.verify(self.b,self.s);self.assertEqual(r['variants'],1);self.assertFalse(r['release_authorized']);self.assertEqual(self.b,a.build(self.s,self.p))
    def test_wrong_scope(self):
        s={**self.s,'source_fingerprint':'b'*64};self.reject(lambda:a.verify(self.b,s))
    def test_empty(self):self.reject(lambda:a.build({**self.s,'variants':[]},{}))
    def test_id_traversal(self):
        for name in ('../foo','a/b','con','lpt9','a.','A','a\x00b'):
            with self.subTest(name=name):
                s=copy.deepcopy(self.s);s['variants'][0]['id']=name;self.reject(lambda:a.build(s,self.p))
    def test_duplicate(self):self.reject(lambda:a.build({**self.s,'variants':self.s['variants']*2},self.p))
    def test_wrong_dimensions(self):self.reject(lambda:a.check_png(png(),2,1))
    def test_ancillary(self):self.reject(lambda:a.check_png(png(extra=chunk(b'tEXt',b'private\0example')),1,1))
    def test_trailing_png(self):self.reject(lambda:a.check_png(png()+b'junk',1,1))
    def test_crc(self):self.reject(lambda:a.check_png(png()[:-1]+b'\0',1,1))
    def test_filter(self):self.reject(lambda:a.check_png(png(b'\x05abc'),1,1))
    def test_inflate_overflow(self):self.reject(lambda:a.check_png(png(b'\0'*100000),1,1))
    def test_inflate_trailing_stream(self):self.reject(lambda:a.check_png(png(compressed=zlib.compress(b'\0abc')+zlib.compress(b'extra')),1,1))
    def test_inflate_truncated(self):self.reject(lambda:a.check_png(png(compressed=zlib.compress(b'\0abc')[:-1]),1,1))
    def test_rehashed_gallery(self):self.reject(lambda:a.verify(self.mutate('index.html',b'<script>1</script>'),self.s))
    def test_rehashed_metadata(self):self.reject(lambda:a.verify(self.mutate('images/one.png',png(extra=chunk(b'tEXt',b'private\0example'))),self.s))
    def test_approval(self):
        f=self.files();m=json.loads(f['manifest.json']);m['visual_approval']='PASS';f['manifest.json']=a.enc(m);self.reject(lambda:a.verify(a.canonical_zip(f),self.s))
    def test_zip_extra(self):self.reject(lambda:a.verify(self.b+b'extra',self.s))
    def test_zip_prefix(self):self.reject(lambda:a.verify(b'extra'+self.b,self.s))
    def test_extra_member(self):self.reject(lambda:a.verify(a.canonical_zip({**self.files(),'extra.txt':b'1'}),self.s))
    def test_missing(self):
        f=self.files();del f['images/one.png'];self.reject(lambda:a.verify(a.canonical_zip(f),self.s))
    def test_case_alias(self):
        f=self.files();f['images/ONE.png']=f.pop('images/one.png');self.reject(lambda:a.verify(a.canonical_zip(f),self.s))
    def test_duplicate_member(self):
        out=io.BytesIO(self.b)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');
            with zipfile.ZipFile(out,'a') as z:z.writestr('images/one.png',png())
        self.reject(lambda:a.verify(out.getvalue(),self.s))
    def test_dup_json(self):self.reject(lambda:a.parse(b'{"a":1,"a":2}'))
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a';p.write_bytes(b'a');l=Path(d)/'l';
            try: l.symlink_to(p)
            except OSError: self.skipTest('Symlink unavailable')
            self.reject(lambda:a.read_regular(l,10))
    def test_no_unknown_scope_fields(self):self.reject(lambda:a.build({**self.s,'approval':True},self.p))
    def test_no_fake_pixels(self):self.reject(lambda:a.check_png(png(b'\0ab'),1,1))

class IdentityAndPathTests(unittest.TestCase):
    def setUp(self):
        self.s = {'schema_version':1,'project':'test','source_fingerprint':'a'*64,
                  'variants':[{'id':'one','category':'screen','theme':'dark','state':'default','width':1,'height':1}]}
        self.blob = a.build(self.s, {'images/one.png':png(b'\0abc')})

    def test_exact_external_identity(self):
        report = a.verify(self.blob, self.s, a.sha(self.blob))
        self.assertEqual(report['archive_identity'], 'MATCH_RECORDED')
        self.assertEqual(report['identity_authority'], 'NOT_VERIFIED')
        self.assertFalse(report['release_authorized'])
        self.assertEqual(a.verify(self.blob,self.s)['archive_identity'], 'NOT_SUPPLIED')

    def test_rebuilt_valid_replacement_not_same_identity(self):
        replacement = a.build(self.s, {'images/one.png':png(b'\0xyz')})
        self.assertNotEqual(a.sha(self.blob), a.sha(replacement))
        self.assertEqual(a.verify(replacement,self.s)['archive_identity'], 'NOT_SUPPLIED')
        with self.assertRaisesRegex(a.PackError, 'EXPECT_ARCHIVE_MISMATCH'):
            a.verify(replacement,self.s,a.sha(self.blob))

    def test_bad_expected_identity(self):
        for digest in ('', 'main', 'A'*64, True, 'b'*64):
            with self.subTest(digest=digest), self.assertRaises(a.PackError):
                a.verify(self.blob,self.s,digest)

    def test_directory_size_before_parser(self):
        b = bytearray(self.blob)
        size = struct.unpack_from('<L',b,len(b)-10)[0]
        struct.pack_into('<L',b,len(b)-10,size+1)
        from unittest.mock import patch
        with patch.object(a.zipfile, 'ZipFile', side_effect=AssertionError('parser reached')):
            with self.assertRaisesRegex(a.PackError,'ZIP_DIRECTORY'):
                a.verify(bytes(b),self.s)

    def test_declared_count_before_parser(self):
        b=bytearray(self.blob);struct.pack_into('<H',b,len(b)-12,65535)
        from unittest.mock import patch
        with patch.object(a.zipfile, 'ZipFile', side_effect=AssertionError('parser reached')):
            with self.assertRaisesRegex(a.PackError,'ZIP_DIRECTORY'):
                a.verify(bytes(b),self.s)

    def test_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_bytes(b'123');h=p.with_name('hard')
            try: os.link(p,h)
            except OSError: self.skipTest('Hardlink unavailable')
            self.assertEqual(p.stat().st_nlink,2)
            for path in (p,h):
                with self.assertRaisesRegex(a.PackError,'FILE_TYPE'):a.read_regular(path,10)

    def test_ancestor_alias_rejected_for_read_and_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'real';p.mkdir();(p/'data').write_bytes(b'123');l=p.with_name('alias')
            try: l.symlink_to(p,target_is_directory=True)
            except OSError: self.skipTest('Directory symlink unavailable')
            with self.assertRaisesRegex(a.PackError,'DIRECTORY_ALIAS'):a.read_regular(l/'data',10)
            with self.assertRaisesRegex(a.PackError,'DIRECTORY_ALIAS'):a.write_new(l/'new',self.blob)
            self.assertFalse((p/'new').exists())

    def test_parent_escape_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'child';p.mkdir();q=p.parent/'data';q.write_bytes(b'123')
            with self.assertRaisesRegex(a.PackError,'PATH_PARENT'):a.read_regular(p/'..'/'data',10)

    def test_output_is_exclusive_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip';a.write_new(p,self.blob)
            self.assertEqual(p.read_bytes(),self.blob)
            with self.assertRaises(FileExistsError):a.write_new(p,b'other')
            self.assertEqual(p.read_bytes(),self.blob)

    def test_output_symlink_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_bytes(b'preserve');l=p.with_name('out')
            try:l.symlink_to(p)
            except OSError:self.skipTest('Symlink unavailable')
            with self.assertRaises(OSError):a.write_new(l,self.blob)
            self.assertEqual(p.read_bytes(),b'preserve')

if __name__=='__main__': unittest.main()
