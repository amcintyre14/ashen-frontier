"""Stand-ins for Pythonista modules so tests can build screens off the iPad.
Never used on the iPad: Pythonista has the real ones."""
LANDSCAPE='landscape'
class Point:
    def __init__(s,x,y): s.x=x; s.y=y
class Action:
    @staticmethod
    def move_by(dx,dy,d=0): return ['move_by',dx,dy,d]
    @staticmethod
    def move_to(x,y,d=0): return ['move_to',x,y,d]
    @staticmethod
    def fade_to(a,d=0): return ['fade_to',a,d]
    @staticmethod
    def wait(d): return ['wait',d]
    @staticmethod
    def scale_to(x,d=0): return ['wait',d]
    @staticmethod
    def remove(): return ['remove']
    @staticmethod
    def sequence(*acts):
        if len(acts)==1 and isinstance(acts[0],(list,tuple)) and acts[0] and isinstance(acts[0][0],list): acts=acts[0]
        return ['sequence',list(acts)]
    @staticmethod
    def group(*acts): return ['group',list(acts)]

def _dur(a):
    k=a[0]
    if k in ('move_by','move_to'): return a[3]
    if k=='fade_to': return a[2]
    if k=='wait': return a[1]
    if k=='remove': return 0
    if k=='sequence': return sum(_dur(x) for x in a[1])
    if k=='group': return max([_dur(x) for x in a[1]] or [0])
def _apply(node,a,t0,t1):
    # advance action a from local time t0 to t1
    k=a[0]
    if k=='sequence':
        s=0
        for x in a[1]:
            d=_dur(x); lo,hi=max(t0,s),min(t1,s+d)
            if hi>lo or (d==0 and s>=t0 and s<=t1): _apply(node,x,lo-s,hi-s)
            s+=d
    elif k=='group':
        for x in a[1]: _apply(node,x,t0,min(t1,_dur(x)))
    elif k=='move_by':
        d=a[3] or 1e-9; f=(min(t1,d)-min(t0,d))/d
        node.position=(node.position[0]+a[1]*f,node.position[1]+a[2]*f)
    elif k=='move_to':
        d=a[3]
        if not hasattr(node,'_mt') or node._mt[0] is not a:
            node._mt=(a,tuple(node.position))
        sx,sy=node._mt[1]; f=1.0 if d<=0 else min(1.0,t1/d)
        node.position=(sx+(a[1]-sx)*f, sy+(a[2]-sy)*f)
    elif k=='fade_to':
        node.alpha=a[1] if t1>=a[2] else node.alpha
    elif k=='remove':
        node.remove_from_parent()
def tick(root,dt):
    stack=[root]
    while stack:
        n=stack.pop(); stack.extend(n.children)
        for item in list(getattr(n,'_actions',[])):
            a,t=item
            _apply(n,a,t,t+dt); item[1]=t+dt
            if item[1]>=_dur(a): n._actions.remove(item)
class Node:
    def __init__(self, position=(0,0), parent=None, **kw):
        self.position=position; self.children=[]; self.parent=None; self.alpha=1; self.z_position=0; self.x_scale=1.0
        self.anchor_point=(0.5,0.5)
        for k,v in kw.items(): setattr(self,k,v)
        if parent is not None: parent.add_child(self)
    def add_child(self,n): n.parent=self; self.children.append(n)
    def remove_from_parent(self):
        if self.parent: self.parent.children.remove(self); self.parent=None
    def remove_all_actions(self):
        self._actions=[]
    def run_action(self,a):
        if not hasattr(self,'_actions'): self._actions=[]
        self._actions.append([a,0.0])
class SpriteNode(Node):
    def __init__(self, texture=None, color='white', size=(1,1), **kw):
        assert len(size)==2 and size[0]>=0 and size[1]>=0, size
        Node.__init__(self, **kw); self.color=color; self.size=size; self.texture=texture
class LabelNode(Node):
    def __init__(self, text='', font=('Helvetica',20), **kw):
        assert isinstance(text,str); Node.__init__(self, **kw); self.text=text; self.font=font; self.color='white'
class Scene(Node):
    def __init__(self): Node.__init__(self); self.dt=1/60
def run(*a,**k): pass

import os as _os
class Texture:
    def __init__(self, path):
        assert _os.path.exists(path), path
        self.path = path
        from PIL import Image as _I
        self.size = _I.open(path).size
