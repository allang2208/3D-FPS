from r18 import *
sys.path.insert(0,str(HERE/'AR07'))
p=HERE/'AR07/revisions.py'
s=code(p);require(s.count("Q/'Contacts01'")==2,p)
sys.argv=[str(p),'LiveContacts02']
exec(compile(s.replace("Q/'Contacts01'","Q/'LiveContacts01'"),str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})
