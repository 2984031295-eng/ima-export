import argparse, hashlib, json, os, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit
from collections import deque

ROOT = Path.home()/'Downloads'/'ima知识库'
EXT = {1:'pdf',3:'docx',4:'pptx',5:'xlsx',7:'md',9:'jpg',13:'txt',14:'xmind',15:'m4a',20:'html',21:'epub'}
class Problem(Exception): pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def request(req, consume):
    for n in range(3):
        try:
            with build_opener(NoRedirect).open(req, timeout=60) as r:
                if r.status != 200: raise Problem('响应不完整')
                return consume(r)
        except HTTPError as e:
            if e.code not in (429,500,502,503,504) or n==2:
                raise Problem('HTTP %s'%e.code)
        except (ConnectionError,TimeoutError,OSError) as e:
            if n==2: raise Problem('网络或文件读写失败')
        time.sleep(2**(n+1))

def client(cid,key):
    if not cid or not key: raise Problem('请填写两项凭证')
    def api(method,**data):
        time.sleep(.35)
        req=Request('https://ima.qq.com/openapi/wiki/v1/'+method,json.dumps(data).encode(),
            {'ima-openapi-clientid':cid,'ima-openapi-apikey':key,'Content-Type':'application/json',
             'ima-openapi-ctx':'skill_version=1.1.10'})
        res=request(req,json.load)
        if str(res.get('code',0))!='0':
            raise Problem('ima 返回错误 '+str(res['code'])+'，请检查权限和凭证')
        if not isinstance(res.get('data'),dict): raise Problem('ima 返回格式异常')
        return res['data']
    return api

def pages(api,method,**params):
    cursor=''
    seen=set()
    while True:
        d=api(method,cursor=cursor,limit=20,**params)
        yield d
        cursor=d.get('next_cursor')
        if d.get('is_end') or (not cursor and d.get('is_end') is None): return
        if not cursor or cursor in seen: raise Problem('翻页异常，请重新运行')
        seen.add(cursor)

def libraries(api,q):
    method,params='search_knowledge_base',dict(query=q)
    return [{'id':str(i.get('kb_id') or i['id']),'name':i.get('kb_name') or i['name']} for d in pages(api,method,**params)
            for i in (d.get('info_list') or d.get('addable_knowledge_base_list') or [])]

def clean(name):
    return re.sub(r'[<>"|?*/\\:\x00-\x1f]','_',name or '')[:64].strip(' .') or '未命名'

def tag(uid):
    return hashlib.sha256(str(uid).encode()).hexdigest()[:10]

def folder(parent,name,uid):
    p=parent/(clean(name)+'_'+tag(uid))
    if p.is_symlink(): raise Problem('目录为符号链接')
    p.mkdir(exist_ok=True,parents=True)
    return p

def download(api,mid,title,dest):
    base=clean(Path(title).stem)+'_'+tag(mid)
    for p in dest.glob('*_'+tag(mid)+'.*'):
        if p.name.startswith(base+'.') and not p.is_symlink() and p.is_file() and p.stat().st_size:
            return '已有'
    info=api('get_media_info',media_id=mid)
    kind=int(info.get('media_type',0))
    if kind not in EXT: return '非文件或未支持类型 '+str(kind)
    ui=info.get('url_info') or {}
    url=ui.get('url','')
    parts=urlsplit(url)
    if not url: raise Problem('无原件链接或无权限')
    if (parts.scheme!='https' or parts.username is not None or parts.port not in (None,443)
            or not (parts.hostname or '').endswith(('.myqcloud.com','.qq.com','.qcloud.com'))):
        raise Problem('原件域名未支持')
    def save(r):
        mime=r.headers.get_content_type()
        if (mime=='text/html' and kind!=20) or mime in ('application/xml','application/json'):
            raise Problem('返回内容疑似错误页')
        ext=EXT[kind]
        for name in (urlsplit(url).path,r.headers.get_filename() or '',title):
            suffix=Path(name).suffix[1:].lower()
            if suffix in set(EXT.values())|{'doc','xls','ppt','csv','png','jpeg','webp','mp3','wav','aac','gif','htm'}:
                ext=suffix
        target=dest/(base+'.'+ext)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
                tmp=Path(f.name)
                while True:
                    chunk=r.read(262144)
                    if not chunk: break
                    f.write(chunk)
                if not f.tell() or int(r.headers.get('Content-Length',f.tell()))!=f.tell():
                    raise Problem('文件为空或不完整')
            os.link(tmp,target)
        finally:
            if tmp: tmp.unlink(missing_ok=True)
        return '已下载'
    return request(Request(url,headers=ui.get('headers') or {}),save)

def sync(api,kb,log,root_dir=ROOT):
    root=folder(root_dir,kb['name'],kb['id'])
    queue=deque([('',root)])
    seen={kb['id']}
    with (root/('下载记录-'+time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.txt')).open('x',encoding='utf8',buffering=1) as out:
        log('report',out.name)
        def record(result,p,title):
            line=result+'　'+str((p/clean(title)).relative_to(root))
            print(line,file=out)
            log(result,line)
        while queue:
            fid,p=queue.popleft()
            try:
                args=dict(knowledge_base_id=kb['id'])
                if fid: args['folder_id']=fid
                for d in pages(api,'get_knowledge_list',**args):
                    for row in (d.get('knowledge_list') or [])+(d.get('folder_list') or []):
                        item=row.get('folder_info') or row.get('knowledge_info') or row
                        title=item.get('title') or item.get('name') or '未命名'
                        try:
                            mid=item.get('media_id')
                            sub=item.get('folder_id')
                            if str(item.get('media_type'))=='99':
                                sub,mid=sub or mid,None
                            if sub and not mid:
                                if sub not in seen:
                                    queue.append((sub,folder(p,title,sub)))
                                    seen.add(sub)
                                continue
                            if not mid: raise Problem('无法识别条目')
                            if str(item.get('media_type')) in ('2','6','11','12','16'):
                                result='非文件类型 '+str(item['media_type'])
                            else:
                                result=download(api,mid,title,p)
                        except Exception as e: result=error(e)
                        record(result,p,title)
            except Exception as e: record(error(e),p,'目录读取失败')

def error(e):
    return str(e) if isinstance(e,Problem) else '处理异常 '+type(e).__name__

CONFIG=Path.home()/'.config'/'ima-export'/'account.json'

def emit(**data):
    print(json.dumps(data,ensure_ascii=False),flush=True)

def credentials():
    for c,k in [('IMA_CLIENT_ID','IMA_API_KEY'),('IMA_OPENAPI_CLIENTID','IMA_OPENAPI_APIKEY')]:
        if os.getenv(c) or os.getenv(k):
            if not (os.getenv(c) and os.getenv(k)): raise Problem('请补全同一组 ima 环境变量')
            return os.environ[c],os.environ[k]
    if CONFIG.exists():
        data=json.loads(CONFIG.read_text(encoding='utf8'))
        return data['client_id'],data['api_key']
    d=Path.home()/'.config'/'ima'
    if all((d/f).is_file() for f in ('client_id','api_key')):
        return tuple((d/f).read_text(encoding='utf8').strip() for f in ('client_id','api_key'))
    raise Problem('需要授权，请在本机运行 setup')

def parse_config(value):
    if len(value)<=8192:
        rows=value.strip().splitlines()
        fields={}
        if len(rows)==2:
            for row in rows:
                m=re.fullmatch(r'\s*(API\s+Key|Client\s+ID)\s*[:：]\s*([!-~]+)\s*',row,re.I)
                if not m or '*' in m[2]: break
                fields[m[1].lower().split()[0]]=m[2]
            if len(fields)==2:
                return fields['client'],fields['api']
    raise Problem('未识别到完整授权信息。请用腾讯官网第 2 步 API Key 弹窗底部的「一键复制」，再重新连接。')

def ask():
    if sys.platform=='darwin':
        dialog=Path(__file__).with_name('paste.swift')
        result=subprocess.run(['/usr/bin/swift',str(dialog)],capture_output=True,text=True)
        if result.returncode==20: raise Problem('授权已取消')
        if result.returncode: raise Problem('无法打开粘贴框，请检查 Mac 命令行开发工具和桌面权限')
        return result.stdout
    if sys.platform=='win32' or os.getenv('DISPLAY'):
        try:
            import tkinter as tk
            root=tk.Tk()
        except Exception:
            raise Problem('请在本机桌面运行 setup 或设置环境变量')
        import webbrowser
        root.title('连接你的 ima 知识库')
        root.resizable(False,False)
        bg,blue,muted='#f8faff','#215bda','#53617a'
        root.configure(bg=bg)
        scale=max(1,root.winfo_fpixels('1i')/96)
        def px(n): return round(n*scale)
        def font(size,bold=False):
            return ('Microsoft YaHei UI',-px(size),'bold' if bold else 'normal')
        def label(text,size,fg,bold=False):
            widget=tk.Label(root,text=text,font=font(size,bold),fg=fg,bg=bg,
                            anchor='w',justify='left',wraplength=px(400))
            widget.pack(fill='x',padx=px(28),pady=(px(23 if bold else 7),0))
            return widget
        label('连接你的 ima 知识库',23,blue,True)
        label('在腾讯授权页第 2 步，点 API Key 弹窗底部的「一键复制」，再回到这里粘贴。',14,muted)
        field=tk.Canvas(root,width=px(404),height=px(62),highlightthickness=0,
                        bg=bg,cursor='xterm',takefocus=True)
        field.pack(padx=px(26),pady=(px(16),0))
        status=label('',12,muted)
        bar=tk.Frame(root,bg=bg)
        bar.pack(padx=px(28),pady=px(22),fill='x')
        value=''
        def paint(error=False):
            color='#117256' if value else ('#a54b19' if error else muted)
            edge=color if value or error else '#759ef4'
            field.delete('all')
            def rounded(x,y,w,h,r,stroke):
                coords=[x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,
                        x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
                field.create_polygon(*map(px,coords),smooth=True,outline=stroke,
                                     width=px(1),fill='white')
            rounded(2,2,400,58,13,edge)
            rounded(20,23,14,17,3,edge)
            rounded(23,21,8,5,2,edge)
            for y in (30,34):
                field.create_line(px(23),px(y),px(31),px(y),fill=edge)
            hint='••••••••   ••••••••' if value else ('请重新粘贴' if error else '在此粘贴授权信息')
            field.create_text(px(46),px(31),text=hint,anchor='w',font=font(15),fill=muted)
            for x,w,key in [(292,46,'Ctrl'),(338,20,'+'),(358,28,'V')]:
                if key!='+': rounded(x,19,w,24,6,'#cbd3e0')
                field.create_text(px(x+w/2),px(31),text=key,font=font(12,True),fill=muted)
            msg='已识别两项信息，点击「连接」验证。' if value else (
                '缺少授权信息。请复制 API Key 弹窗里的完整内容。' if error else
                '粘贴后隐藏内容，连接成功后保存在本机。')
            status.config(text=msg,fg=color)
            connect.config(state='normal' if value else 'disabled',bg=blue if value else '#e4e8f0')
        def paste(event):
            nonlocal value
            value=''
            try:
                raw=root.clipboard_get()
                parse_config(raw)
            except (tk.TclError,Problem):
                paint(True)
            else:
                value=raw
                paint()
            return 'break'
        def cancel(event=None):
            nonlocal value
            value=''
            root.destroy()
        def button(text,command,fg,background):
            return tk.Button(bar,text=text,command=command,font=font(14),fg=fg,bg=background,
                             relief='flat',cursor='hand2',pady=px(5),borderwidth=0)
        def open_page():
            webbrowser.open('https://ima.qq.com/agent-interface')
        button('打开授权页 ↗',open_page,blue,bg).pack(side='left')
        connect=button('连接',root.destroy,'white',blue)
        connect.pack(side='right',ipadx=px(24))
        button('取消',cancel,'#172031','white').pack(side='right',padx=px(10),ipadx=px(24))
        root.bind('<Control-v>',paste)
        root.bind('<<Paste>>',paste)
        root.bind('<Escape>',cancel)
        field.bind('<Button-1>',lambda e: field.focus_set())
        field.focus_set()
        root.protocol('WM_DELETE_WINDOW',cancel)
        paint()
        root.mainloop()
        if not value: raise Problem('授权已取消')
        return value
    raise Problem('请在本机桌面运行 setup 或设置环境变量')

def setup():
    if any(os.getenv(k) for k in ('IMA_CLIENT_ID','IMA_API_KEY','IMA_OPENAPI_CLIENTID','IMA_OPENAPI_APIKEY')):
        raise Problem('当前使用环境变量，请直接更新对应环境变量')
    cid,key=parse_config(ask())
    items=libraries(client(cid,key),'')
    CONFIG.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=CONFIG.parent,delete=False,encoding='utf8') as f:
        tmp=Path(f.name)
        json.dump(dict(client_id=cid,api_key=key),f)
    try: os.replace(tmp,CONFIG)
    finally: tmp.unlink(missing_ok=True)
    return items

def choose(items,args):
    if args.all: return items
    chosen=[]
    for val in args.name or args.ref or []:
        matches=[i for i in items if (i['name'] if args.name else tag(i['id']))==val]
        if len(matches)!=1: raise Problem('名称或编号不唯一或已失效，请重新 list 并按 ref 选择')
        if matches[0] not in chosen: chosen.append(matches[0])
    return chosen

def main():
    os.umask(0o077)
    if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf8')
    p=argparse.ArgumentParser()
    cmd=p.add_subparsers(dest='op',required=True)
    cmd.add_parser('list')
    cmd.add_parser('setup')
    ex=cmd.add_parser('export')
    group=ex.add_mutually_exclusive_group(required=True)
    group.add_argument('--name',action='append')
    group.add_argument('--ref',action='append')
    group.add_argument('--all',action='store_true')
    ex.add_argument('--out',default=str(ROOT))
    args=p.parse_args()
    if args.op=='setup': items=setup()
    else:
        api=client(*credentials())
        items=libraries(api,'')
    items=sorted({i['id']:i for i in items}.values(),key=lambda i:(i['name'],i['id']))
    if args.op!='export':
        emit(libraries=[dict(number=n,name=i['name'],ref=tag(i['id'])) for n,i in enumerate(items,1)])
        return 0
    selection=choose(items,args)
    if not selection: raise Problem('没有可导出的知识库')
    dest=Path(args.out).expanduser().resolve()
    totals=dict(downloaded=0,existing=0,skipped=0,failed=0)
    for kb in selection:
        stats=dict.fromkeys(totals,0)
        emit(event='start',name=kb['name'])
        def log(result,line):
            if result=='report':
                emit(event='report',path=line)
                return
            key={'已下载':'downloaded','已有':'existing'}.get(result)
            if not key: key='skipped' if result.startswith('非文件') else 'failed'
            stats[key]+=1
            totals[key]+=1
            if sum(stats.values())%10==0: emit(event='progress',**stats)
        try: sync(api,kb,log,dest)
        except Exception as e:
            log('失败','')
            emit(event='error',reason=error(e))
        emit(event='library_done',name=kb['name'],**stats)
    emit(event='done',destination=str(dest),**totals)
    return 2 if totals['failed'] else 0

if __name__=='__main__':
    try: sys.exit(main())
    except Exception as e:
        emit(error=error(e))
        sys.exit(1)
