#!/usr/bin/env python3
"""Narrow draft visual pack: bounded PNG subset, deterministic gallery and ZIP.
No network, no extraction, no approval, no universal untrusted archive guarantee.
"""
from __future__ import annotations
import argparse, hashlib, html, io, json, os, re, stat, struct, sys, zipfile, zlib
from pathlib import Path

MAX_ARCHIVE = 16 * 1024 * 1024
MAX_MEMBER = 4 * 1024 * 1024
MAX_SCOPE = 256 * 1024
MAX_VARIANTS = 64
MAX_PIXELS = 4_194_304
MAX_TOTAL_PIXELS = 32_000_000
ID = re.compile(r'[a-z][a-z0-9-]{0,62}\Z')
DIGEST = re.compile(r'[a-f0-9]{64}\Z')
RESERVED = {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}
SIGNATURE = b'\x89PNG\r\n\x1a\n'

class PackError(ValueError):
    pass

def require(ok, code):
    if not ok: raise PackError(code)

def sha(data): return hashlib.sha256(data).hexdigest()
def enc(obj): return (json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)+'\n').encode('ascii')
def pairs(rows):
    out = {}
    for key,value in rows:
        require(key not in out, 'DUPLICATE_KEY'); out[key]=value
    return out

def parse(data):
    require(len(data)<=MAX_SCOPE,'JSON_SIZE')
    return json.loads(data.decode('utf-8'),object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(PackError('JSON_NUMBER')))

def fields(data,names): require(isinstance(data,dict) and set(data)==set(names),'FIELDS')
def ident(v):
    require(isinstance(v,str) and ID.fullmatch(v) and v not in RESERVED,'ID'); return v

def scope_rows(scope):
    fields(scope,('schema_version','project','source_fingerprint','variants'))
    require(type(scope['schema_version']) is int and scope['schema_version']==1,'VERSION')
    ident(scope['project']); require(isinstance(scope['source_fingerprint'],str) and DIGEST.fullmatch(scope['source_fingerprint']),'SOURCE')
    rows=scope['variants']; require(isinstance(rows,list) and 1<=len(rows)<=MAX_VARIANTS,'VARIANT_COUNT')
    seen=set(); total=0
    for row in rows:
        fields(row,('id','category','theme','state','width','height'))
        name=ident(row['id']); require(name not in seen,'DUPLICATE_VARIANT');seen.add(name)
        for k in ('category','theme','state'): ident(row[k])
        w,h=row['width'],row['height'];require(type(w) is int and type(h) is int and 1<=w<=4096 and 1<=h<=4096 and w*h<=MAX_PIXELS,'DIMENSIONS')
        total+=w*h; require(total<=MAX_TOTAL_PIXELS,'PIXEL_BUDGET')
    return sorted(rows,key=lambda x:x['id'])

def ordinary(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
            not getattr(info, 'st_file_attributes', 0) &
            getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def plain_directory(path):
    # Static alias check. Caller owns the ancestors and excludes concurrent writers.
    # This is not a directory-handle traversal or a hostile filesystem sandbox.
    path = Path(path).absolute()
    require('..' not in path.parts, 'PATH_PARENT')
    for component in (*reversed(path.parents), path):
        info = component.lstat()
        require(stat.S_ISDIR(info.st_mode) and
                not getattr(info, 'st_file_attributes', 0) &
                getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0), 'DIRECTORY_ALIAS')
    return path


def read_regular(path,limit):
    path = Path(path)
    plain_directory(path.parent)
    before=path.lstat();require(ordinary(before),'FILE_TYPE')
    require(0<before.st_size<=limit,'FILE_SIZE')
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NONBLOCK',0)|getattr(os,'O_NOFOLLOW',0))
    try:
        with os.fdopen(fd,'rb',closefd=False) as stream:
            info=os.fstat(fd);require(ordinary(info) and os.path.samestat(before,info),'FILE_CHANGED')
            raw=stream.read(limit+1);after=os.fstat(fd);current=path.lstat()
            require(os.path.samestat(after,current) and info.st_size==after.st_size==len(raw) and info.st_mtime_ns==after.st_mtime_ns and ordinary(after) and ordinary(current),'FILE_CHANGED')
    finally: os.close(fd)
    require(0<len(raw)<=limit,'FILE_SIZE');return raw

def check_png(data,w,h):
    """Only RGB8 or RGBA8 non-interlaced, no ancillary chunks, bounded inflate.
    Validates row framing and filters, not visual quality or all PNG variants.
    """
    require(8<len(data)<=MAX_MEMBER and data.startswith(SIGNATURE),'PNG_SIGNATURE')
    pos=8; chunks=[]; parts=[]; bpp=0
    while pos<len(data):
        require(len(chunks)<1024 and len(data)-pos>=12,'PNG_CHUNK_LIMIT')
        n,kind=struct.unpack_from('>I4s',data,pos);end=pos+12+n
        require(end<=len(data),'PNG_CHUNK_LENGTH');payload=data[pos+8:end-4]
        require(zlib.crc32(kind+payload)&0xffffffff==struct.unpack_from('>I',data,end-4)[0],'PNG_CRC')
        if kind==b'IHDR':
            require(not chunks and n==13,'PNG_IHDR');aw,ah,depth,ct,comp,filt,interlace=struct.unpack('>IIBBBBB',payload)
            require((aw,ah)==(w,h) and depth==8 and ct in (2,6) and (comp,filt,interlace)==(0,0,0),'PNG_PROFILE');bpp=3 if ct==2 else 4
        elif kind==b'IDAT':
            require(chunks and chunks[-1] in (b'IHDR',b'IDAT') and n>0,'PNG_ORDER');parts.append(payload)
        elif kind==b'IEND':
            require(parts and n==0 and end==len(data),'PNG_END')
        else: raise PackError('PNG_CHUNK_NOT_ALLOWED')
        chunks.append(kind);pos=end
    require(chunks and chunks[-1]==b'IEND','PNG_END')
    rowbytes=w*bpp+1;expected=h*rowbytes
    try:
        d=zlib.decompressobj();raw=d.decompress(b''.join(parts),expected+1)
    except zlib.error as exc: raise PackError('PNG_DEFLATE') from exc
    require(len(raw)==expected and d.eof and not d.unused_data and not d.unconsumed_tail,'PNG_INFLATE_LENGTH')
    require(all(raw[i]<=4 for i in range(0,len(raw),rowbytes)),'PNG_FILTER')

def gallery(scope,rows):
    name=html.escape(scope['project']); out=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\' file:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>Design pack — draft</title><style>body{font:16px system-ui;margin:24px;color:#20242a;background:#f4f1eb}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}article{padding:12px;border:1px solid #777}img{width:100%;height:220px;object-fit:contain;background:#ddd}a{color:#254b61}</style>',f'<h1>{name} — DRAFT</h1><p>Recorded scope only. Visual approval and production not verified.</p><main>']
    for row in rows:
        n=html.escape(row['id']);path=f'images/{n}.png';out.append(f'<article><h2>{n}</h2><a href="{path}"><img src="{path}" alt="{n}" loading="lazy"></a><p>{row["width"]} × {row["height"]} · {row["theme"]} / {row["state"]}</p></article>')
    return (''.join(out)+'</main></html>\n').encode('utf-8')

def canonical_zip(files):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for n,b in sorted(files.items()):
            i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=(stat.S_IFREG|0o644)<<16;z.writestr(i,b)
    blob=stream.getvalue();require(len(blob)<=MAX_ARCHIVE,'ARCHIVE_SIZE');return blob

def build(scope,images):
    rows=scope_rows(scope); names={f'images/{r["id"]}.png' for r in rows};require(set(images)==names,'IMAGE_SET')
    require(sum(len(b) for b in images.values())<=MAX_ARCHIVE,'ARCHIVE_SIZE')
    for row in rows: check_png(images[f'images/{row["id"]}.png'],row['width'],row['height'])
    files=dict(images);files['scope.json']=enc(scope);files['index.html']=gallery(scope,rows)
    files['manifest.json']=enc({'schema_version':1,'scope_sha256':sha(files['scope.json']),'stage':'DRAFT','visual_approval':'NOT_VERIFIED','source_authenticity':'NOT_VERIFIED','runtime_acceptance':'NOT_VERIFIED','full_project':'NOT_VERIFIED','files':[{'path':n,'sha256':sha(b),'bytes':len(b)} for n,b in sorted(files.items())]})
    return canonical_zip(files)

def check_zip_directory(blob, expected):
    # The canonical ZIP uses no comments, extras, ZIP64 or multi-disk fields.
    # Bound central-directory parsing before calling ZipFile: the exact number
    # of ASCII name bytes and fixed 46-byte headers are known from the scope.
    require(len(blob) >= 22, 'ZIP_DIRECTORY')
    magic, disk, first_disk, disk_count, count, size, offset, comment = struct.unpack_from(
        '<4s4H2LH', blob, len(blob)-22)
    require(magic == b'PK\x05\x06' and disk == first_disk == comment == 0
            and disk_count == count == len(expected)
            and size == sum(46 + len(n.encode('ascii')) for n in expected)
            and offset + size == len(blob)-22, 'ZIP_DIRECTORY')


def verify(blob,scope,expected_sha256=None):
    rows=scope_rows(scope);names={f'images/{r["id"]}.png' for r in rows};expected=names|{'scope.json','manifest.json','index.html'}
    require(0<len(blob)<=MAX_ARCHIVE,'ARCHIVE_SIZE')
    digest = sha(blob)
    if expected_sha256 is not None:
        require(isinstance(expected_sha256,str) and DIGEST.fullmatch(expected_sha256), 'EXPECT_DIGEST')
        require(digest == expected_sha256, 'EXPECT_ARCHIVE_MISMATCH')
    check_zip_directory(blob, expected)
    files={}
    try:
        with zipfile.ZipFile(io.BytesIO(blob),'r',allowZip64=False) as z:
            entries=z.infolist();require(len(entries)==len(expected),'MEMBER_COUNT')
            total=0
            for e in entries:
                n=e.filename;require(n in expected and n not in files and e.orig_filename==n,'MEMBER_NAME')
                require(e.compress_type==zipfile.ZIP_STORED and e.flag_bits==0 and stat.S_IFMT(e.external_attr>>16)==stat.S_IFREG and 0<e.file_size<=MAX_MEMBER and e.compress_size==e.file_size,'MEMBER_SCOPE')
                total+=e.file_size;require(total<=MAX_ARCHIVE,'ARCHIVE_SIZE')
                with z.open(e) as f: b=f.read(MAX_MEMBER+1)
                require(len(b)==e.file_size,'MEMBER_SIZE');files[n]=b
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc: raise PackError('ZIP_INVALID') from exc
    require(set(files)==expected,'MEMBER_SET')
    require(files['scope.json']==enc(scope),'SCOPE_MISMATCH')
    rebuilt=build(scope,{n:files[n] for n in names})
    require(blob==rebuilt,'CANONICAL_MISMATCH')
    return {'status':'DRAFT_PACK_VERIFIED','variants':len(rows),'archive_bytes':len(blob),'archive_sha256':digest,'scope_sha256':sha(enc(scope)),'archive_identity': 'MATCH_RECORDED' if expected_sha256 is not None else 'NOT_SUPPLIED','identity_authority':'NOT_VERIFIED','source_authenticity':'NOT_VERIFIED','visual_approval':'NOT_VERIFIED','runtime_acceptance':'NOT_VERIFIED','full_project':'NOT_VERIFIED','release_authorized':False}

def write_new(path, blob):
    path = Path(path)
    plain_directory(path.parent)
    flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0) |
             getattr(os, 'O_NOFOLLOW', 0))
    # If a write is interrupted, preserve the partial new file for diagnosis.
    # Never overwrite existing content or claim power-loss durability.
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        require(stream.write(blob) == len(blob), 'OUTPUT_SHORT_WRITE')
    require(read_regular(path, MAX_ARCHIVE) == blob, 'OUTPUT_CHANGED')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('build','verify'));p.add_argument('--scope',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--images',type=Path);p.add_argument('--expect-sha256',help='Independent previously recorded archive digest; verify only');a=p.parse_args()
    try:
        scope=parse(read_regular(a.scope,MAX_SCOPE));rows=scope_rows(scope)
        if a.mode=='build':
            require(a.images is not None and a.expect_sha256 is None,'BUILD_ARGUMENTS')
            plain_directory(a.images)
            # Caller controls all ancestors and concurrent writes. No hostile-root guarantee.
            images={};total=0
            for r in rows:
                n=r['id']+'.png'; b=read_regular(a.images/n,MAX_MEMBER);total+=len(b);require(total<=MAX_ARCHIVE,'ARCHIVE_SIZE');images['images/'+n]=b
            blob=build(scope,images);result=verify(blob,scope)
            write_new(a.archive, blob)
        else:
            require(a.images is None,'UNEXPECTED_IMAGES');result=verify(read_regular(a.archive,MAX_ARCHIVE),scope,a.expect_sha256)
        print(json.dumps(result,sort_keys=True));return 0
    except (OSError,ValueError,TypeError,KeyError,RecursionError,OverflowError) as e:
        print(str(e) if isinstance(e,PackError) else 'INPUT_INVALID',file=sys.stderr);return 2
if __name__=='__main__': sys.exit(main())
