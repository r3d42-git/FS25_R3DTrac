-- Local visual state only. The standard Wipers specialization owns both motors.
R3DWipe = {}

function R3DWipe.prerequisitesPresent(specializations)
    return SpecializationUtil.hasSpecialization(Wipers, specializations)
end

function R3DWipe.registerEventListeners(vehicleType)
    SpecializationUtil.registerEventListener(vehicleType, "onLoad", R3DWipe)
    SpecializationUtil.registerEventListener(vehicleType, "onPostUpdate", R3DWipe)
end

local function collect(node, wanted)
    local key = getName(node)
    if wanted[key] == false then
        wanted[key] = node
    end
    for i = 0, getNumOfChildren(node) - 1 do
        collect(getChildAt(node, i), wanted)
    end
end

function R3DWipe:onLoad()
    if not self.isClient then return end
    local nodes = {Frontscheibe_glass=false, Heckscheibe_glass=false,
                   wiperFront=false, wiperBack=false}
    collect(self.components[1].node, nodes)
    self.r3dWipePanes = {}
    local function pane(glass, spindle, limit)
        if not glass or not spindle or not getHasShaderParameter(glass, "wipePass") then
            Logging.warning("R3D-trac: missing wiper, pane or wipePass parameter")
            return
        end
        table.insert(self.r3dWipePanes, {glass=glass, spindle=spindle, limit=math.rad(limit),
            position=0, direction=0, duration=0, previous=0, pause=10, idle=10})
    end
    pane(nodes.Frontscheibe_glass, nodes.wiperFront, 78)
    pane(nodes.Heckscheibe_glass, nodes.wiperBack, 76)
end

local function track(p, dt, rain)
    local _, _, angle = getRotation(p.spindle)
    local pos = math.min(1, math.max(0, .5 + angle / (2 * p.limit)))
    local step = pos - p.position
    if math.abs(step) > .00001 then
        local direction = step > 0 and 1 or -1
        local duration = math.max(.65, math.min(2, dt / math.abs(step)))
        if direction ~= p.direction then
            p.previous, p.pause = p.duration, p.idle
            p.direction, p.duration = direction, duration
        else
            p.duration = p.duration + .22 * (duration - p.duration)
        end
        p.idle = 0
        p.position = pos
    else
        -- A clear patch must not collect fresh beads after rain has stopped.
        if rain > .01 then p.idle = math.min(10, p.idle + dt) end
        if p.oldIdle == p.idle and p.rain == rain then return end
    end
    p.oldIdle, p.rain = p.idle, rain
    -- Per-instance values keep two tractors with different intervals independent.
    setShaderParameter(p.glass, "wipePass", pos, p.direction*p.duration, p.previous, p.pause, false)
    setShaderParameter(p.glass, "wipeWeather", p.idle, rain, 0, 0, false)
end

function R3DWipe:onPostUpdate(dt)
    if self.r3dWipePanes == nil or dt <= 0 then return end
    local rain = 0
    if self.spec_wipers ~= nil then
        rain = self.spec_wipers.lastRainScale or 0
    end
    for _, pane in ipairs(self.r3dWipePanes) do
        track(pane, dt * .001, rain)
    end
end
