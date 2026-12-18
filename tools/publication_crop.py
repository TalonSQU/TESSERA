"""Integer center-crop simulation; not a native platform preview."""
def simulate(width, height, target_width, target_height, regions):
    if any(type(n) is not int or not 1 <= n <= 100000 for n in (width,height,target_width,target_height)):
        raise ValueError('dimensions')
    if type(regions) is not list or len(regions)>128:
        raise ValueError('regions')
    if width*target_height >= height*target_width:
        w,h = height*target_width//target_height,height
    else:
        w,h = width,width*target_height//target_width
    if not w or not h:
        raise ValueError('empty crop')
    x,y = (width-w)//2,(height-h)//2
    clipped=[]
    for i,box in enumerate(regions):
        if type(box) not in (tuple,list) or len(box)!=4 or any(type(n) is not int for n in box):
            raise ValueError('region')
        l,t,r,b=box
        if not (0<=l<r<=width and 0<=t<b<=height):
            raise ValueError('region bounds')
        if not (x<=l and y<=t and r<=x+w and b<=y+h):
            clipped.append(i)
    return {'crop':[x,y,x+w,y+h],'clipped_ordinals':clipped,'native_preview':'NOT_VERIFIED'}
