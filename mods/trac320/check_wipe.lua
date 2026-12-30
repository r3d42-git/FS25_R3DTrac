-- Simulate only the engine calls used by the local rain listener.
dofile(arg[1])
local calls = 0
function getName(n) return n.name end
function getNumOfChildren(n) return #n end
function getChildAt(n, i) return n[i+1] end
function getRotation(n) return 0, 0, math.rad(n.angle) end
function getHasShaderParameter(n, k) return n.glass and k == "wipePass" end
function setShaderParameter(n, k, a, b, c, d, shared)
    assert(shared == false and n.glass)
    n[k] = {a,b,c,d}
    calls = calls + 1
end
local function near(a,b) assert(math.abs(a-b)<.00001, a.." vs "..b) end
local function tractor()
    local front = {name="Frontscheibe_glass",glass=true}
    local rear = {name="Heckscheibe_glass",glass=true}
    local f = {name="wiperFront",angle=-78}
    local r = {name="wiperBack",angle=-76}
    local root = {name="cab", f, r, {name="glass",front,rear}}
    local v = {isClient=true,components={{node=root}},spec_wipers={lastRainScale=1}}
    R3DWipe.onLoad(v)
    R3DWipe.onPostUpdate(v,16)
    return v,front,rear,f,r
end
local server = {isClient=false}
R3DWipe.onLoad(server)
R3DWipe.onPostUpdate(server,16)
assert(calls==0)
for _,time in ipairs({1.2/.75,1.2/1.1}) do
    local v,a,b,f,r=tractor()
    local other,still=tractor()
    near(a.wipePass[2],0)
    near(b.wipeWeather[1],10)
    local n=calls
    R3DWipe.onPostUpdate(v,16)
    assert(calls==n)
    for _,sign in ipairs({1,-1}) do
        for i=1,100 do
            f.angle=sign*(i/50-1)*78
            R3DWipe.onPostUpdate(v,time*10)
            near(a.wipePass[1],.5+f.angle/156)
            near(a.wipePass[2],sign*time)
            near(a.wipePass[3],sign==1 and 0 or time)
            near(a.wipePass[4],sign==1 and 10 or 0)
            near(a.wipeWeather[1],0)
            near(b.wipePass[2],0)
        end
    end
    for i=1,200 do
        r.angle=(1-math.abs(i-100)/50)*76
        R3DWipe.onPostUpdate(v,10)
        near(b.wipePass[1],.5+r.angle/152)
        near(b.wipePass[2],i<=100 and 1 or -1)
    end
    near(a.wipeWeather[1],2)
    near(b.wipeWeather[1],0)
    f.angle=-78+156*.01/time
    R3DWipe.onPostUpdate(v,10)
    near(a.wipePass[4],2)
    v.spec_wipers.lastRainScale=0
    R3DWipe.onPostUpdate(v,1000)
    near(a.wipeWeather[1],0)
    near(a.wipeWeather[2],0)
    near(still.wipeWeather[1],10)
    near(still.wipePass[2],0)
end
print("Wischertest OK")
