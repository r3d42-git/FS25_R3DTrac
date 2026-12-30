-- LuaJIT double for LS25 callbacks. No game code or archive code is executed.
g_currentModDirectory = "tractor/"
bit32 = bit
function Class(t) t.__index=t return t end
Event={new=function(mt) return setmetatable({},mt) end}
function InitEventClass(t,n) assert(n=="R3DDriveRequestEvent") end
InputAction={R3D_4WD=91,R3D_FRONT_LOCK=92,R3D_REAR_LOCK=93}
g_i18n={getText=function(_,s) return s end}
g_inputBinding={setActionEventText=function(_,id,text) id.text=text end}
local bg={}
local meter={speedBg=bg,scalePixelToScreenVector=function(self,s)
    return s[1]*self.scale/self.w,s[2]*self.scale/self.h
end}
local function viewport(w,h,zoom)
    meter.w,meter.h,meter.scale=w,h,h/1080*zoom
    bg.width,bg.height=meter:scalePixelToScreenVector({234,234})
    bg.x,bg.y=1-350*meter.scale/w,14*meter.scale/h
end
viewport(1920,1080,1)
local function close(a,b) assert(math.abs(a-b)<1e-5, a.." ~= "..b) end
local warnings,draws,bars,logs,texts={},0,0,{},{}
g_languageShort="de"
function math.clamp(x,lo,hi) return math.max(lo,math.min(hi,x)) end
Logging={info=function(fmt,...) logs[#logs+1]=string.format(fmt,...) end}
RenderText={ALIGN_LEFT=0,ALIGN_RIGHT=1}
local alignment
function setTextAlignment(n) alignment=n end
function setTextColor(r,g,b,a) assert(a==1) end
function renderText(x,y,size,text)
    local i=#texts%5+1
    assert(x>0 and y>=0 and y+size<bg.y+bg.height)
    close(size*meter.h,(i<=2 and 9 or 8.25)*meter.scale)
    close((x-bg.x)*meter.w,({-138,-138,-1,-1,30})[i]*.75*meter.scale)
    close((bg.y+bg.height-y)*meter.h,({97,143.5,97,143.5,49})[i]*.75*meter.scale)
    assert(alignment==(#texts%5<2 and 0 or 1))
    texts[#texts+1]=text
end
g_currentMission={hud={speedMeter=meter},showBlinkingWarning=function(_,s)
    warnings[s]=(warnings[s] or 0)+1
end}
GuiUtils={getUVs=function(t,size) assert(size[1]==2048 and size[2]==1024) return t end}
Overlay={}
function Overlay.new(file,x,y,w,h)
    assert(file=="tractor/r3dDriveHud.dds")
    return {setPosition=function(_,a,b) x,y=a,b end,setDimension=function(_,a,b) w,h=a,b end,
        setUVs=function(self,t) self.cell=t[1]/512+4*t[2]/256 self.bar=t[3]==128 end,
        render=function(self)
            if self.bar then
                assert(x>=0 and x+w<bg.x and y>=0 and y+h<bg.y+bg.height)
                assert(w>0 and w*meter.w<=102.75*meter.scale+1e-6)
                close(h*meter.h,3*meter.scale)
                close((bg.x-x)*meter.w,103.5*meter.scale)
                bars=bars+1
                return
            end
            assert(x>=0 and x+w<=1 and y>=0 and y+h<bg.y+bg.height)
            close(w*meter.w,229.5*meter.scale)
            close(h*meter.h,120*meter.scale)
            -- The cutout must be concentric with the dial, even on ultrawide.
            close((x+w*394/306-bg.x)*meter.w,117*meter.scale)
            close((bg.y+bg.height-(y+h*26/160))*meter.h,116.25*meter.scale)
            draws=draws+1
        end,delete=function(self) self.deleted=true end}
end
function getName(n) return n.name end
function getNumOfChildren(n) return #n end
function getChildAt(n,i) return n[i+1] end
function setVisibility(n,v) n.visible=v end
function setRotation(n,x,y,z) assert(x==0 and y==0) n.angle=math.deg(z) end
function removeAllDifferentials(n) n.graph={} end
function addDifferential(n,l,w,r,w2,t,s)
    assert(w==w2 and t==.5)
    table.insert(n.graph,{left=l,right=r,wheel=w,t=t,s=s})
end
function updateDifferential(n,i,t,s)
    local a=assert(n.graph[i+1])
    assert(a.wheel and t>=.18 and t<=.82)
    a.t,a.s=t,s
end
function getWheelShapeAxleSpeed(n,i) assert(n.physics.wheelShape==i) return n.speed end
function getWheelShapeSlip(n,i) assert(n.physics.wheelShape==i) return n.slip,.7 end
local owner,server={isServer=false},{isServer=true}
function streamWriteBool(s,b) table.insert(s,b) return b end
function streamReadBool(s) assert(#s>0) return table.remove(s,1) end
streamWriteUIntN,streamReadUIntN=streamWriteBool,streamReadBool
NetworkUtil={writeNodeObject=streamWriteBool,readNodeObject=streamReadBool}
dofile(arg[1])
local overrides={}
SpecializationUtil={registerOverwrittenFunction=function(_,key,fn) overrides[key]=fn end}
R3DDrive.registerOverwrittenFunctions({})
assert(overrides.getSpeedLimit and overrides.addToPhysics)
local function checkLimit(v,locked)
    -- Check the native return pair and the lower of implement / drivetrain limits.
    for _,limit in ipairs({math.huge,65,22,15,9}) do
        local function original(obj,working)
            assert(obj==v and working==true)
            return limit,limit==9
        end
        local result,check=overrides.getSpeedLimit(v,original,true)
        assert(result==(locked and math.min(15,limit) or limit))
        assert(check==(locked or limit==9))
    end
end
checkLimit({},false)
local function vehicle(host,localView)
    local root={name="root"}
    for i,k in ipairs({"r3dDrive4WD","r3dDriveFront","r3dDriveRear"}) do
        root[i]={name=k}
        root[i+3]={name="FW_"..k.."Toggle"}
    end
    local v=setmetatable({isServer=host,isClient=localView,isAddedToPhysics=true,active=true,
        components={{node=root}},wheels={},speed=0,builds=0,
        spec_motorized={motorizedNode={},differentials={}}},{__index=R3DDrive})
    for i,r in ipairs({1.8,1.9,1.2}) do v.spec_motorized.differentials[i]={torqueRatio=.5,maxSpeedRatio=r} end
    for i=1,4 do
        local w={speed=1,slip=0,physics={wheelShape=40+i,radius=.8,hasGroundContact=true}}
        function w.physics:setSuspensionMultipliers(spring,damping)
            assert(v.isServer and v.isAddedToPhysics)
            self.updates = (self.updates or 0)+1
            self.springMultiplier,self.dampingMultiplier = spring,damping
        end
        w.node=w v.wheels[i]=w
    end
    function v:getMotorLoadPercentage() return self.load or 0 end
    function v:getIsMotorStarted() return not self.stopped end
    function v:getWheelFromWheelIndex(i) return self.wheels[i] end
    function v:updateMotorProperties() assert(self.isServer) self.builds=self.builds+1 end
    function v:getNextDirtyFlag() return 16 end
    function v:raiseDirtyFlags(mask) assert(self.isServer and mask==16) self.mask=mask end
    function v:getLastSpeed() return self.speed end
    function v:getIsActiveForInput(ignore) assert(ignore) return self.active end
    function v:getOwnerConnection() return owner end
    function v:getIsControlled() return self.active end
    function v:clearActionEventsTable(e) for k in pairs(e) do e[k]=nil end end
    function v:addActionEvent(e,k,obj,cb,up,down,repeatPress)
        assert(obj==self and not up and down and not repeatPress)
        e[k]={fire=function() cb(obj,k) end} return true,e[k]
    end
    function v:check(a,f,r)
        local d=self.r3dDrive
        checkLimit(self,f or r)
        for i,b in ipairs({a,f,r}) do
            assert(d.state[i]==b)
            if self.isClient then
                assert(root[i].visible==b and math.abs(root[i+3].angle-(b and 16 or -16))<.001)
                if i==1 then
                    assert(d.ids[i].text==({"R3D_4WD_AUTO","R3D_4WD_ON","R3D_4WD_OFF"})[d.mode+1])
                else
                    assert(d.ids[i].text:match(b and "_OFF$" or "_ON$"))
                end
            end
        end
        if d.overlay then
            local cell=(a and 1 or 0)+(d.mode==1 and 2 or 0)+(f and 4 or 0)+(r and 8 or 0)
            if d.hill>0 then cell=({4,6,12})[(f and 1 or 0)+(r and 2 or 0)] end
            assert(d.overlay.cell==cell)
        end
        if self.isServer then
            local g=self.spec_motorized.motorizedNode.graph
            assert(#g==(a and 3 or 1))
            local rear=g[a and 2 or 1]
            assert(rear.left==43 and rear.right==44 and rear.wheel and rear.s==(r and 1 or 1.9))
            if a then
                assert(g[1].left==41 and g[1].right==42 and g[1].wheel and g[1].s==(f and 1 or 1.8))
                assert(not g[3].wheel and g[3].left==0 and g[3].right==1 and g[3].s==1.2)
            else assert(not f) end
        else assert(self.builds==0) end
    end
    v:onLoad()
    v:onRegisterActionEvents(false,true)
    v:onUpdate(16)
    return v
end
local v=vehicle(true,true)
local e=v.r3dDrive.events
v:onDraw()
v:check(false,false,false)
local resolutions={{1280,720},{1366,768},{1280,1024},{1920,1080},{1920,1200},
    {2560,1440},{3440,1440},{3840,2160},{5120,1440},{5120,2880}}
for _,size in ipairs(resolutions) do
    for _,zoom in ipairs({.75,1,1.25,1.5,2}) do
        viewport(size[1],size[2],zoom)
        v:onDraw()
    end
end
viewport(1920,1080,1)
v.active=false v:onDraw() e[91].fire() v.active=true
meter.isVisible=false v:onDraw() meter.isVisible=true
g_currentMission.hud.isVisible=false v:onDraw() g_currentMission.hud.isVisible=true
assert(draws==1+5*#resolutions and bars==0 and #texts==draws*5 and alignment==0)
e[93].fire() v:check(false,false,true)
v.wheels[4].speed=-10 v:onUpdate(100)
assert(v.spec_motorized.motorizedNode.graph[1].t>.5)
e[92].fire() v:check(true,true,true)
v.wheels[1].speed=10 v:onUpdate(100)
local g=v.spec_motorized.motorizedNode.graph
assert(g[1].t<.5 and g[2].t>.5 and g[3].t==.5)
e[91].fire() v:check(true,true,true) assert(warnings.r3dUnlockFront==1)
e[92].fire() v:check(true,false,true)
e[91].fire() v:check(true,false,true)
e[91].fire() v:check(false,false,true)
e[93].fire() v:check(false,false,false)
e[91].fire() v:check(false,false,false)
e[91].fire() v:check(true,false,false)
e[92].fire() v:check(true,true,false)
v.speed=15 e[93].fire() v:onUpdate(80) v:check(true,true,true)
for _,speed in ipairs({15.1,14.7,8,2,0,-12,-15,-15.1,-18}) do
    v.speed=speed v:onUpdate(80) v:check(true,true,true)
end
e[93].fire() v:check(true,true,false)
e[93].fire() v:check(true,true,false) assert(warnings.r3dSlowDown==1)
e[92].fire() v:check(true,false,false)
assert(v.spec_motorized.motorizedNode.graph[1].t==.5)
v.speed=15.01 e[93].fire() e[92].fire() assert(warnings.r3dSlowDown==3)
v.speed=-15 e[93].fire() v:check(true,false,true)
v.speed=16 e[93].fire() v:check(true,false,false)
v.speed=0 v:onUpdate(100) v:check(true,false,false)
local builds=v.builds
v:addToPhysics(function() return true end) v:onUpdate(16) assert(v.builds==builds+1)
v.wheels[1].physics.wheelShape=nil e[91].fire() v:check(true,false,false)
local overlay=v.r3dDrive.overlay
v:onDelete() assert(overlay.deleted)

-- Continuous high load, a brief relief, then a complete headland turn.
local field=vehicle(true,true)
field:onDraw()
local d=field.r3dDrive
assert(d.mode==1 and d.overlay.cell==2)
local function step(ms,load,expected)
    field.load=load
    while ms>0 do
        local dt=math.min(33,ms)
        field:onUpdate(dt)
        ms=ms-dt
    end
    field:check(expected,false,false)
end
logs={}
field.speed=36
step(4000,.86,false)
step(10000,.65,false)
assert(#logs==9 and logs[1]:find("EIN Last>90%/2500ms oder Schlupf>10% sofort | AUS Last<75% und Schlupf<8%/5000ms",1,true))
field.speed=9
step(2499,.99,false)
step(50,.90,false)
step(2499,.91,false)
step(1,.91,true)
assert(logs[#logs]:find("Motorlast AUTO 4x4",1,true) and logs[#logs]:find("Timer=2500ms",1,true))
assert(field.builds==2 and d.overlay.cell==3)
step(4999,.1,true)
step(100,.75,true)
step(4999,.65,true)
step(1,.65,false)
assert(logs[#logs]:find("Entlastung AUTO 4x2",1,true) and logs[#logs]:find("Timer=5000ms",1,true))
assert(field.builds==3)

-- Brake slip, sideways motion, stationary noise and unloaded wheels do not
-- engage 4WD. Either rear tyre can request it, including in reverse.
for _,i in ipairs({3,4}) do
    local w=field.wheels[i]
    field.speed=9
    w.speed=2 w.slip=.4 step(100,.2,false)
    field.speed=0 w.speed=.1 step(100,.2,false)
    w.speed=4 w.physics.hasGroundContact=false step(100,.2,false)
    w.physics.hasGroundContact=true
    field.speed=-9 w.speed=-4 w.slip=-.10 step(100,.2,false)
    w.slip=-.11 step(16,.2,true)
    assert(logs[#logs]:find("Schlupf AUTO 4x4",1,true))
    field:onDraw()
    assert(texts[#texts-1]=="11,0 %" and texts[#texts-2]=="20,0 %")
    w.slip=.08 step(5500,.1,true)
    w.slip=.079 step(4999,.1,true)
    step(1,.1,false)
    w.slip=0
end
step(2500,.91,true)
field.stopped=true step(16,.9,false)
step(2000,.95,false)
field.stopped=false
step(1400,.9,false)
local cycle=d.events[91].fire
cycle() assert(d.mode==2) step(6000,.1,true)
cycle() assert(d.mode==0) step(6000,1,false)
d.events[92].fire() field:check(true,true,false)
d.events[92].fire() field:check(false,false,false)
field.mask=nil
cycle() assert(d.mode==1 and field.mask==16)
step(2499,.99,false)
d.events[93].fire() field:onUpdate(1) field:check(true,false,true)
field.load=.1 field:onUpdate(5000) field:check(false,false,true)
d.events[92].fire() field:onUpdate(7000) field:check(true,true,true)
d.events[92].fire() field:onUpdate(4999) field:check(true,false,true)
field:onUpdate(1) field:check(false,false,true)

local host,client=vehicle(true,false),vehicle(false,true)
local stream={}
host:onWriteStream(stream,owner) client:onReadStream(stream,server)
client:onDraw() client:check(false,false,false)
local request
g_client={getServerConnection=function() return {sendEvent=function(_,event) request=event end} end}
client.r3dDrive.events[92].fire() client:check(false,false,false)
request:writeStream(stream,server)
assert(stream[1]==client) stream[1]=host
local received=R3DDriveRequestEvent.emptyNew()
received:readStream(stream,{isServer=false}) host:check(false,false,false)
host.speed=16 received:run(owner) host:check(false,false,false)
host.speed=15 received:run(owner) host:check(true,true,false)
for _,mask in ipairs({0,host.mask}) do
    host:onWriteUpdateStream(stream,owner,mask)
    client:onReadUpdateStream(stream,123,server) client:check(mask~=0,mask~=0,false)
    assert(#stream==0)
end
host.speed=16 received:run(owner) host:check(true,false,false)
host:onWriteUpdateStream(stream,owner,host.mask)
client:onReadUpdateStream(stream,124,server) client:check(true,false,false)
host.load=.1 host:onUpdate(5000)
host:onWriteUpdateStream(stream,owner,host.mask)
client:onReadUpdateStream(stream,125,server) client:check(false,false,false)
host.load=.92 host:onUpdate(2500)
host:onWriteUpdateStream(stream,owner,host.mask)
client:onReadUpdateStream(stream,126,server) client:check(true,false,false)
assert(client.r3dDrive.mode==1)
client:onDraw()
assert(texts[#texts-2]=="92,0 %" and texts[#texts-1]=="0,0 %")
received.button=1
for _,mode in ipairs({2,0,1}) do
    host.mask=nil received:run(owner)
    assert(host.mask==16)
    host:onWriteUpdateStream(stream,owner,host.mask)
    client:onReadUpdateStream(stream,127,server)
    assert(client.r3dDrive.mode==mode and #stream==0)
    client:check(mode==2,false,false)
end
host.speed=0 host.load=1
host.wheels[3].slip=.125 host.wheels[4].slip=1
host:onUpdate(200)
host:onWriteStream(stream,owner) client:onReadStream(stream,server)
client:onDraw()
assert(texts[#texts-2]=="100,0 %" and texts[#texts-1]=="100,0 %" and #stream==0)
host.stopped=true host:onUpdate(16)
host:onWriteUpdateStream(stream,owner,host.mask)
client:onReadUpdateStream(stream,128,server)
client:onDraw()
assert(texts[#texts-2]=="0,0 %" and texts[#texts-1]=="0,0 %")
local count=#logs
for i=1,1000 do host:onUpdate(16) end
assert(#logs==count)

-- A common crossfall on both axles must not trigger the ascent controller.
local hill=vehicle(true,true)
local hd=hill.r3dDrive
local function slope(g)
    for i,w in ipairs(hill.wheels) do
        local p=w.physics
        p.lastContactX=i<=2 and 3 or 0
        p.lastContactY=(i<=2 and g*.03 or 0)+(i%2==0 and .13 or -.13)
        p.lastContactZ=i%2==0 and 1 or -1
    end
end
local function drive(ms)
    while ms>0 do
        local dt=math.min(25,ms)
        hill:onUpdate(dt)
        ms=ms-dt
    end
end
hill.movingDirection=1 hill.speed=11 hill.load=.95
slope(0) drive(5000) hill:check(true,false,false)
slope(5.9) drive(2000) hill:check(true,false,false)
slope(8) hill.speed=15 drive(2000) hill:check(true,false,false)
hill.speed=12 hill.movingDirection=-1 drive(2000) hill:check(true,false,false)
hill.movingDirection=1 hill.load=.849 drive(2000) hill:check(true,false,false)
hill.load=.85 drive(1499) hill:check(true,false,false)
drive(1) hill:onDraw() hill:check(true,true,true)
assert(hd.hill==3 and texts[#texts]=="8,0%" and hd.overlay.cell==12)
assert(logs[#logs]:find("Berg AUTO 4x4",1,true))
hill:onWriteStream(stream,owner) client:onReadStream(stream,server)
client:onDraw() client:check(true,true,true)
assert(client.r3dDrive.hill==3 and texts[#texts]=="8,0%")
hill.speed=15 hill.load=.97 slope(3.2) drive(6000) hill:check(true,true,true)
slope(2.9) drive(2999) hill:check(true,true,true)
hill.wheels[1].physics.hasGroundContact=false
drive(4000) hill:check(true,true,true)
hill:onDraw() assert(texts[#texts]=="–")
hill.wheels[1].physics.hasGroundContact=true
drive(2999) hill:check(true,true,true)
drive(1) hill:check(true,false,false)
assert(hd.hill==0 and logs[#logs]:find("Kuppe AUTO 4x4",1,true))
assert(logs[#logs]:find("Kuppe=3000ms",1,true))
hill:onWriteUpdateStream(stream,owner,hill.mask)
client:onReadUpdateStream(stream,130,server) client:check(true,false,false)
assert(client.r3dDrive.hill==0 and #stream==0)

-- Manually reopening an axle vetoes re-engagement until the crest.
local btn=hd.events
hill.speed=10 slope(9) drive(1500)
btn[92].fire() drive(4000) hill:check(true,false,true)
assert(hd.hill==2)
btn[92].fire() hill:check(true,true,true)
slope(-4) drive(3000) hill:check(true,true,false)
assert(hd.hill==0 and not hd.inhibit)
btn[92].fire()
slope(8) drive(1500) hill:check(true,true,true)
btn[93].fire() hill:check(true,true,false)
assert(hd.hill==1)
btn[92].fire() drive(5000) hill:check(true,false,false)
slope(0) drive(3000)
slope(7) drive(1500) hill:check(true,true,true)
btn[91].fire() drive(4000) hill:check(true,false,false)
assert(hd.mode==2 and hd.hill==0)
btn[91].fire() drive(3000) hill:check(false,false,false)
slope(0) btn[91].fire() drive(3000)
slope(8) drive(1500) hill:check(true,true,true)
hill.stopped=true drive(25) hill:check(false,false,false)
local first,second=d.bars[1],d.bars[2]
field:onDelete() assert(first.deleted and second.deleted)

-- Exercise the host controller at different frame rates, including reversing,
-- a sudden stop, low-speed wheelspin and re-insertion into physics.
for _,dt in ipairs({10,16,33,50}) do
    local tractor = vehicle(true,false)
    local state = tractor.r3dDrive
    local left = tractor.wheels[1].physics
    local function run(speed,ms)
        tractor.speed = speed
        local before = state.roadPercent
        for i=1,math.ceil(ms/dt) do
            tractor:onUpdate(dt)
            local now = state.roadPercent
            assert(now>=0 and now<=100 and math.abs(now-before)<=14)
            before = now
        end
        return before
    end
    local function rates(percent)
        assert(state.roadPercent == percent)
        for i,w in ipairs(tractor.wheels) do
            local p = w.physics
            local front = i<=2
            assert(p.updates==left.updates)
            close(p.springMultiplier*(front and 54 or 42),
                  (front and 54 or 42)+(front and 30 or 54)*percent/100)
            close(p.dampingMultiplier*(front and 38 or 40),
                  (front and 38 or 40)+(front and 22 or 28)*percent/100)
        end
    end
    rates(0)
    tractor.wheels[3].speed,tractor.wheels[3].slip=60,.35
    run(10,3000) run(15,1000) rates(0)
    assert(left.updates==1 and state.state[1])
    assert(math.abs(run(23.5,2500)-50)<=1)
    rates(state.roadPercent)
    run(32,3000) rates(100)
    local writes = left.updates
    run(65,4000) rates(100)
    assert(left.updates==writes and logs[#logs]:find("Fahrwerk=100%",1,true))
    assert(run(0,100)>0)
    run(0,3000) rates(0)
    run(-35,3000) rates(100)
    tractor.isAddedToPhysics=false
    run(0,500) rates(100)
    tractor.isAddedToPhysics=true
    tractor:addToPhysics(function() return true end)
    tractor:onUpdate(dt) rates(0)
end
local remote=vehicle(false,true)
remote.speed=50 remote:onUpdate(2000)
assert(remote.wheels[1].physics.updates==nil)
if arg[2] then
    local file=assert(io.open(arg[2],"w"))
    for _,line in ipairs(logs) do file:write(line,"\n") end
    file:close()
end
print("Antriebstest OK")
