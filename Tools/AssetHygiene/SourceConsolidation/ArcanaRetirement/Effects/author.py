"""Recover recipe anchors, editable atlas layouts, mesh faces, shader inputs and authoring intent.
The parser never runs the author's scripts or follows absolute paths embedded in receipts."""
import ast,collections,gzip,hashlib,io,json,math,re,struct,wave,zlib
from pathlib import Path
from collections import defaultdict
from ue_meta import need
from routing import logical,PATH,stem

def role(s):
    if re.search(r'duplicate|clone|copy|duplicate_asset',s,re.I):return 'copy-or-donor'
    if re.search(r'load|read|get_asset|source',s,re.I):return 'load'
    if re.search(r'build|bake|texture|save|create|import|material|export',s,re.I):return 'build-or-save'
    return 'reference'
def literal(node,env):
    if isinstance(node,ast.Name):return env.get(node.id)
    if isinstance(node,ast.Constant)and isinstance(node.value,(int,float,str)):return node.value
    if isinstance(node,(ast.List,ast.Tuple)):return [literal(x,env)for x in node.elts]
    if isinstance(node,ast.JoinedStr):
        values=[]
        for q in node.values:
            val=literal(q.value,env) if isinstance(q,ast.FormattedValue) else literal(q,env)
            if val is None or isinstance(val,list):return None
            values.append(str(val))
        return ''.join(values)
    if isinstance(node,ast.BinOp)and isinstance(node.op,(ast.Add,ast.Div)):
        a=literal(node.left,env);b=literal(node.right,env)
        if isinstance(a,str)and isinstance(b,str)and len(a)+len(b)<4096:
            return a+'/'+b if isinstance(node.op,ast.Div)else a+b
    return None
def parse_python(s,filename,packages,bynames):
    tree=ast.parse(s,filename=filename)
    env={};sources={};steps=[];refs=set();groups=set();includes=set()
    doc=ast.get_docstring(tree)
    for node in tree.body:
        if isinstance(node,ast.Assign):
            value=literal(node.value,env)
            for t in node.targets:
                if isinstance(t,ast.Name)and value is not None:env[t.id]=value
    seen=set()
    def entry(v,node,op='reference'):
        if not isinstance(v,str)or not v or len(v)>260 or '\n'in v:return
        k=logical(v)if v.startswith('/Game/')else None
        if k:
            if k in packages:
                key=(node.lineno,k,op)
                if key not in seen:sources.setdefault(k,[]).append([node.lineno,op]);seen.add(key)
            elif v.endswith('/')or '.'not in stem(v) and not re.match(r'^(?:M|MI|P|NS|SK|SM|T|S|ATT|CON)_',stem(v)):groups.add(k.rstrip('/'))
            else:refs.add(k)
        elif v.endswith(('.png','.hlsl','.ush','.fbx','.obj','.wav','.exr','.blend','.npz')):includes.add(stem(v.replace('\\','/')))
    for n in ast.walk(tree):
        if isinstance(n,ast.Call):
            callee=ast.unparse(n.func)
            if re.search(r'(^|\b)(?:create_|duplicate_|save_|load_|import_|build_|compile_|make_|pack_|material_|connect_|set_).*',callee):
                vals=[literal(q,env)for q in n.args]
                texts=[q for q in vals if isinstance(q,str) and len(q)<160]
                if texts and any(re.search(r'/Game/|^(NS_|T_|M_|MI_|SM_|S_|User\.)|\.(hlsl|ush)$',q) for q in texts):
                    steps.append([n.lineno,callee[:96],texts[:5]])
                for v in vals:entry(v,n,role(callee))
        if isinstance(n,(ast.Constant,ast.JoinedStr,ast.BinOp)):entry(literal(n,env),n)
    inferred={}
    # Keep suffix matches apart. A naming match is not an import link.
    for n in ast.walk(tree):
        if not isinstance(n,ast.Constant)or not isinstance(n.value,str)or len(n.value)>150:continue
        if n.value not in bynames:continue
        matches=bynames[n.value]
        for asset in matches:
            if asset not in sources and (len(matches)==1 or any(asset.startswith(g+'/')for g in groups)):
                inferred.setdefault(asset,[]).append(n.lineno)
    return dict(purpose=doc.splitlines()[0][:190]if doc else'',fixed=sources,short_name_hints=inferred,
       roots=sorted(groups),external_references=sorted(refs-set(sources)),source_leaves=sorted(includes),operations=sorted(steps))
def numeric_fields(s):
    # Uniform names and declared constants are stored as source expressions; no shader compilation here.
    sig=[list(m.groups())for m in re.finditer(r'\b((?:half|float|double|int|uint|bool)[1-4]?)\s+([A-Za-z_]\w*)\s*=\s*([^;\n]{1,170});',s)]
    tex=sorted(set(re.findall(r'\b(?:Texture2DSample(?:Level|Bias|Grad)?|TextureCubeSample)\s*\(\s*(\w+)',s)))
    return dict(declarations=sig,texture_inputs=tex,functions=sorted(set(re.findall(r'\b(?:float|half|void)[0-4]?\s+(\w+)\s*\(',s))))
def exr(b):
    need(b[:4]==b'v/1\x01','OpenEXR')
    p=8;attrs={}
    while p<len(b) and b[p]:
        k,p=b.index(b'\0',p),p;name=b[p:k].decode('latin1');p=k+1
        k=b.index(b'\0',p);typ=b[p:k].decode('latin1');p=k+1
        n=struct.unpack_from('<I',b,p)[0];p+=4
        need(p+n<=len(b),'attribute bounds')
        if name in ('displayWindow','dataWindow') and typ=='box2i':attrs[name]=list(struct.unpack_from('<4i',b,p))
        if typ=='chlist':
            channels=[];a=p
            while a<p+n and b[a]:
                k=b.index(b'\0',a);channel=b[a:k].decode('latin1')
                channels.append([channel,*struct.unpack_from('<i4xii',b,k+1)]);a=k+17
            attrs['channels']=channels
        p+=n
    return attrs
def media(n,data):
    if n.endswith('.png'):
        need(data[:8]==b'\x89PNG\r\n\x1a\n','PNG source')
        w,h,depth,colour=struct.unpack_from('>IIBB',data,16)
        return dict(width=w,height=h,bits=depth,format=colour)
    if n.endswith('.exr'):return exr(data)
    if n.endswith('.wav'):
        with wave.open(io.BytesIO(data),'rb')as f:
            return dict(rate=f.getframerate(),width=f.getsampwidth(),frames=f.getnframes(),channels=f.getnchannels(),pcm=hashlib.sha256(f.readframes(f.getnframes())).hexdigest())
    if n.endswith('.obj'):
        lines=data.decode('utf-8-sig').splitlines()
        pos=[[float(f)for f in l.split()[1:4]]for l in lines if l.startswith('v ')]
        faces=[[z.split('/')[0]for z in l.split()[1:]]for l in lines if l.startswith('f ')]
        return dict(vertices=len(pos),triangles=sum(len(f)-2 for f in faces),minimum=list(map(min,zip(*pos))),maximum=list(map(max,zip(*pos))),
            uv=sum(l.startswith('vt ')for l in lines),materials=sorted({l[7:]for l in lines if l.startswith('usemtl ')}))
    if n.endswith('.blend'):
        tag=data[:9]
        if tag.startswith(b'BLENDER'):return dict(format='uncompressed Blender source',bytes=len(data))
        if data[:4]==b'\x28\xb5\x2f\xfd':
            chunks,mode,magic=struct.unpack_from('<IBI',data,len(data)-9)
            if 0<chunks<100000 and magic==0x8f92eab1 and not mode:
                lengths=list(struct.iter_unpack('<II',data[-9-8*chunks:-9]))
                return dict(format='seekable Blender source',frames=chunks,bytes=len(data),raw=sum(x[1]for x in lengths))
        return dict(format='Blender source',bytes=len(data))
    return {}
def atlas(metadata,media):
    sheets={}
    for prefix,title in [('MuzzleSmokeMantaflow20260923','MuzzleSmoke'),('RiverSplashNatural20260924','RiverSplash')]:
        stem='SourceAssets/'+prefix+'/'
        x=metadata[stem+'bake-manifest.json']
        if title=='MuzzleSmoke':
            w,h=x['atlas_px'];cols=x['columns'];rows=x['rows'];frames=x['frames'];variants=1;size=x['tile_px'];rate=x['fps_source']
            tex=stem+'T_MuzzleSmokeMantaflowV14.png';channels=x['channel']
        else:
            w,h=x['atlas'];cols,rows=x['grid'];frames=x['frames_per_variant'];variants=x['variants'];size=x['tile'];rate=x['fps']
            tex=stem+'T_RiverSplashPacked.png';channels=x['channels']
        need(media[tex]['width']==w and media[tex]['height']==h and cols*rows==frames*variants and cols*size==w and rows*size==h,tex)
        slots=[]
        for v in range(variants):
            row=[]
            for f in range(frames):
                tile=v*frames+f;sx=tile%cols;sy=tile//cols
                entry=dict(frame=f,pixels=[sx*size,sy*size,size,size],uv_top_left=[sx/cols,sy/rows,(sx+1)/cols,(sy+1)/rows])
                if title=='RiverSplash':
                    src=stem+'variant_'+str(v)+'/Packed_'+str(f+1).zfill(2)+'.exr'
                    need(src in media,src);entry['frame_source']=src
                    entry['transparent']=f+1 in x['empty_frames'][str(v)]
                row.append(entry)
            slots.append(row)
        sheets[title]=dict(texture=tex,channels=channels,rate=rate,tile_px=size,gutter_px=x.get('gutter_px'),variants=slots,
            sampling='Source geometry only. Frame selection, removed empty frames and UV inversion are governed by the shipped shader and later fix receipts.')
    return sheets
def authoring(text,blobs,package_keys,packages):
    basename=defaultdict(list)
    for k in sorted(package_keys):basename[stem(k)].append(k)
    scripts={};links=defaultdict(list);metadata={};receipts={};shaders={};sources={};exceptions={}
    for fn,s in text.items():
        if fn.endswith('.py'):
            v=parse_python(s,fn,package_keys,basename);scripts[fn]=v
            for k in v['fixed']:links[k].append([fn,'declared path'])
            for k in v['short_name_hints']:links[k].append([fn,'short name only'])
        if fn.endswith(('.hlsl','.ush')):shaders[fn]=numeric_fields(s)
        if fn.endswith('.json'):
            try:raw=json.loads(s)
            except ValueError as exc:
                if fn.endswith('author-mcp-01.json') and s.startswith('[node]'):
                    # The old MCP writer stored a textual transcript under this extension.
                    # Read the actual package tokens only; never evaluate the transcript.
                    raw={'source':'MCP transcript','status':s.splitlines()[0][:160]}
                else:
                    exceptions[fn]=str(exc);continue
            metadata[fn]=raw
            if fn.startswith('FData/Content/ColdSteelData/'):continue
            keys=sorted({logical(m[0])for m in PATH.finditer(s)if logical(m[0])in package_keys})
            for k in keys:links[k].append([fn,'receipt or study'])
            receipts[fn]=dict(packages=keys,fields=sorted(raw)if isinstance(raw,dict)else len(raw),
                identity=select_fields(raw,('revision','status','format','version','channel','channels','source','runtime_tested','gameplay_tested','fps','frames','variants','layout','grid')))
    leaves=defaultdict(list)
    for fn,v in blobs.items():
        a=media(fn,v);sources[fn]=a;leaves[stem(fn)].append(fn)
    for fn in shaders:leaves[stem(fn)].append(fn)
    for key,r in packages.items():
        for f in r['attributes'].get('imported_from',[]):
            for original in leaves[f['file']]:
                if original not in blobs:continue
                exact=hashlib.md5(blobs[original]).hexdigest()==str(f['import_md5']).lower()
                links[key].append([original,'confirmed import bytes' if exact else 'matching filename'])
    for script,row in scripts.items():
        row['authored_inputs']={key:leaves[key]for key in row['source_leaves']if leaves[key]}
    skills=metadata['FData/Content/ColdSteelData/skills.json'];tree=metadata['FData/Content/ColdSteelData/skill-tree.json']
    skill_map={k:dict(branch=v['branch'],name=skills[k]['name'],specializations=[x.get('id')for x in tree['specializations'].get(k,{}).get('nodes',[])])for k,v in tree['skills'].items()if k in skills}
    return dict(scripts=scripts,recipes=receipts,shader_programs=shaders,source_media=sources,source_by_package=dict(links),
        atlas_sheets=atlas(metadata,sources),skills=skill_map,unparsed_notes=exceptions)
def select_fields(value,keys):
    return {k:value[k]for k in keys if k in value and len(str(value[k]))<320}if isinstance(value,dict)else{}
