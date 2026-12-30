-- Only installed on the R3D-trac. The server owns the differential graph.
R3DDrive = {}
local AWD, FRONT, REAR = 1, 2, 3
local OFF, AUTO, ON = 0, 1, 2
local nextAction = {[OFF]="R3D_4WD_AUTO", [AUTO]="R3D_4WD_ON", [ON]="R3D_4WD_OFF"}
local LIMIT = 15
local LOAD_ON, LOAD_OFF = .90, .75
local SLIP_ON, SLIP_OFF = .10, .08
local ON_MS, OFF_MS = 2500, 5000
local SAMPLE_MS, LOG_MS = 150, 2000
local modeName = {[OFF]="AUS", [AUTO]="AUTO", [ON]="EIN"}
local actions = {"R3D_4WD", "R3D_FRONT_LOCK", "R3D_REAR_LOCK"}
local names = {"r3dDrive4WD", "r3dDriveFront", "r3dDriveRear"}
local hudFile = g_currentModDirectory .. "r3dDriveHud.dds"
-- The 306 x 160 design is 75% of a HUD unit per grid point.
local hudSize = {306*.75,160*.75}
local atlasSize = {2048,1024}
local hillCells = {4,6,12}
local GRADE_ON, GRADE_OFF, HILL_LOAD = 6, 3, .85
local CLIMB_MS, CREST_MS = 1500, 3000
local FIELD_KMH, ROAD_KMH = 15, 32
local SUSPENSION_MS = 80

function R3DDrive.prerequisitesPresent(specs)
    return SpecializationUtil.hasSpecialization(Motorized, specs)
end

function R3DDrive.registerEventListeners(vehicleType)
    for _, name in ipairs({"onLoad", "onUpdate", "onDraw", "onDelete", "onRegisterActionEvents",
                            "onReadStream", "onWriteStream", "onReadUpdateStream", "onWriteUpdateStream"}) do
        SpecializationUtil.registerEventListener(vehicleType, name, R3DDrive)
    end
end

function R3DDrive.registerOverwrittenFunctions(vehicleType)
    SpecializationUtil.registerOverwrittenFunction(vehicleType, "addToPhysics", R3DDrive.addToPhysics)
    SpecializationUtil.registerOverwrittenFunction(vehicleType, "getSpeedLimit", R3DDrive.getSpeedLimit)
end

-- Drivable combines this limit (km/h) with cruise control in both directions.
-- Recompute from the current implement limit every time, including on unlock.
function R3DDrive:getSpeedLimit(superFunc, onlyIfWorking)
    local limit, check = superFunc(self, onlyIfWorking)
    local d = self.r3dDrive
    if d and (d.state[FRONT] or d.state[REAR]) then
        return math.min(limit, LIMIT), true
    end
    return limit, check
end

function R3DDrive:addToPhysics(superFunc, ...)
    local ok = superFunc(self, ...)
    -- Motorized installs the XML graph again on each physics insertion.
    if ok and self.r3dDrive ~= nil then
        self.r3dDrive.applied = nil
        self.r3dDrive.roadPercent = nil
        self.r3dDrive.suspensionMs = 0
        self.r3dDrive.delay = 0
        self.r3dDrive.climb, self.r3dDrive.crest = 0, 0
    end
    return ok
end

-- Each atlas cell is a complete state. Column = drive, rows = axle locks.
local function display(d)
    if d.overlay ~= nil then
        local cell = (d.state[AWD] and 1 or 0) + (d.mode == AUTO and 2 or 0)
                   + (d.state[FRONT] and 4 or 0) + (d.state[REAR] and 8 or 0)
        if d.hill > 0 then cell = hillCells[math.floor(cell/4)] end
        d.overlay:setUVs(GuiUtils.getUVs({(cell%4)*512,math.floor(cell/4)*256,512,256},atlasSize))
    end
    for i, key in ipairs(actions) do
        local on = d.state[i]
        if d.lamps[i] ~= nil then setVisibility(d.lamps[i], on) end
        if d.levers[i] ~= nil then setRotation(d.levers[i], 0, 0, math.rad(on and 16 or -16)) end
        if d.ids[i] ~= nil then
            local label = i == AWD and nextAction[d.mode] or key .. (on and "_OFF" or "_ON")
            g_inputBinding:setActionEventText(d.ids[i], g_i18n:getText(label))
        end
    end
end

local function number(value)
    local s = string.format("%.1f",value/10)
    if g_languageShort == "de" then s = s:gsub("%.",",") end
    return s
end

local function bar(d,index,x,y,ux,uy,value)
    if value == 0 then return end
    local width = ux*137*value/1000
    local height = uy*4
    local b = d.bars[index]
    if b == nil then
        b = Overlay.new(hudFile,x,y,width,height)
        b:setUVs(GuiUtils.getUVs({1056+(index-1)*256,800,128,40},atlasSize))
        d.bars[index] = b
    else
        b:setPosition(x,y)
        b:setDimension(width,height)
    end
    b:render()
end

local function drawReadings(d,x,y,ux,uy)
    local left,right = x+100*ux,x+237*ux
    local top,bottom = y+84*uy,y+37.5*uy
    bar(d,1,left,y+72*uy,ux,uy,d.loadValue)
    bar(d,2,left,y+25.5*uy,ux,uy,d.slipValue)
    -- Match the small dial numerals, including the slope and percentages.
    local size = 11*uy
    setTextAlignment(RenderText.ALIGN_LEFT)
    setTextColor(.77,.81,.82,1)
    renderText(left,top,12*uy,d.loadLabel)
    renderText(left,bottom,12*uy,d.slipLabel)
    setTextAlignment(RenderText.ALIGN_RIGHT)
    setTextColor(.92,.94,.94,1)
    renderText(right,top,size,number(d.loadValue).." %")
    renderText(right,bottom,size,number(d.slipValue).." %")
    local grade = d.gradeValue == nil and "–" or number(d.gradeValue).."%"
    renderText(x+268*ux,y+132*uy,size,grade)
    setTextColor(1,1,1,1)
    setTextAlignment(RenderText.ALIGN_LEFT)
end

function R3DDrive:onDraw()
    if not self.isClient or not self:getIsActiveForInput(true) then return end
    local hud = g_currentMission.hud
    local meter = hud and hud.speedMeter
    local bg = meter and meter.speedBg
    if not bg or hud.isVisible == false or meter.isVisible == false or bg.visible == false
       or (hud.getIsVisible and not hud:getIsVisible())
       or (meter.getVisible and not meter:getVisible())
       or (g_gui and g_gui:getIsGuiVisible()) then return end
    local d = self.r3dDrive
    local w,h = meter:scalePixelToScreenVector(hudSize)
    if bg.width <= 0 or bg.height <= 0 or h <= 0 or w <= 0 then return end
    -- Use the live meter transform for both axes, including HUD scale and
    -- aspect ratio. The cutout centre (394,134) is (156,155) from speedBg's
    -- top left. The transparent part of the quad extends over the dial.
    local ux,uy = w/306,h/160
    local x = bg.x - 238*ux
    local y = bg.y + bg.height - 181*uy
    if x < 0 or y < 0 or x+w > 1 or y+h > 1 then return end
    if d.overlay == nil then
        d.overlay = Overlay.new(hudFile,x,y,w,h)
        display(d)
    else
        d.overlay:setPosition(x,y)
        d.overlay:setDimension(w,h)
    end
    d.overlay:render()
    drawReadings(d,x,y,ux,uy)
end

function R3DDrive:onDelete()
    local d = self.r3dDrive
    if d and d.overlay then
        d.overlay:delete()
        d.overlay = nil
    end
    if d then
        for _, b in pairs(d.bars) do b:delete() end
        d.bars = {}
    end
end

function R3DDrive:onLoad()
    local d = {mode=AUTO, delay=0, bars={}, hill=0, climb=0, crest=0, inhibit=false,
               state={false,false,false}, lamps={}, levers={}, events={}, ids={},
               load=0, slip=0, speed=0, loadValue=0, slipValue=0, sampleMs=0, logMs=0,
               dirty=self:getNextDirtyFlag(), ratios={}, elapsed=0, suspensionMs=0}
    self.r3dDrive = d
    if self.isClient then
        d.loadLabel = g_i18n:getText("r3dDriveLoad")
        d.slipLabel = g_i18n:getText("r3dDriveSlip")
        local function collect(node)
            local key = getName(node)
            for i, name in ipairs(names) do
                if key == name then d.lamps[i] = node end
                if key == "FW_" .. name .. "Toggle" then d.levers[i] = node end
            end
            for i=0,getNumOfChildren(node)-1 do collect(getChildAt(node,i)) end
        end
        collect(self.components[1].node)
        display(d)
    end
end

-- Use the game's regular log on the physics host. No per-frame output.
local function logDrive(self, reason)
    local d = self.r3dDrive
    local id = self.components[1].node
    if not d.loggedLimits then
        Logging.info("[R3D-AUTO] id=%s EIN Last>%.0f%%/%dms oder Schlupf>%.0f%% sofort | AUS Last<%.0f%% und Schlupf<%.0f%%/%dms",
                     tostring(id),LOAD_ON*100,ON_MS,SLIP_ON*100,LOAD_OFF*100,SLIP_OFF*100,OFF_MS)
        Logging.info("[R3D-AUTO] id=%s Berg ab %.1f%% unter %d km/h Last>=%.0f%%/%dms | Kuppe unter %.1f%%/%dms",
                     tostring(id),GRADE_ON,LIMIT,HILL_LOAD*100,CLIMB_MS,GRADE_OFF,CREST_MS)
        d.loggedLimits = true
    end
    Logging.info("[R3D-AUTO] id=%s %s %s %s km/h=%.1f Last=%.2f%% Schlupf=%.2f%% Timer=%.0fms Sperren=%d/%d Steigung=%s Berg=%d Anstieg=%.0fms Kuppe=%.0fms Fahrwerk=%d%%",
                 tostring(id),reason,modeName[d.mode],d.state[AWD] and "4x4" or "4x2",d.speed,
                 d.load*100,d.slip*100,d.delay,d.state[FRONT] and 1 or 0,d.state[REAR] and 1 or 0,
                 d.grade and string.format("%.2f%%",d.grade) or "?",d.hill,d.climb,d.crest,d.roadPercent or 0)
    d.logMs = 0
end

-- Original wheel indices are independent of front, all-wheel and crab steering.
local function apply(self, awd, front, rear, mode, reason, hill)
    local d, spec = self.r3dDrive, self.spec_motorized
    mode = mode or d.mode
    if not self.isAddedToPhysics or spec == nil or spec.motorizedNode == nil then return false end
    local node, diffs = spec.motorizedNode, spec.differentials
    if diffs == nil or #diffs ~= 3 then return false end
    local f, r, center = diffs[1], diffs[2], diffs[3]
    local fr = front and 1 or f.maxSpeedRatio
    local rr = rear and 1 or r.maxSpeedRatio
    local rebuild = d.applied == nil or awd ~= d.state[AWD]
    local locksChanged = front ~= d.state[FRONT] or rear ~= d.state[REAR]
    if rebuild then
        -- Verify all four handles before touching the current graph.
        local wheels = {}
        for i=1,4 do
            local w = self:getWheelFromWheelIndex(i)
            if w == nil or w.physics == nil or w.physics.wheelShape == nil then return false end
            wheels[i] = w
        end
        d.wheels = wheels
        local function axle(a,b,diff,ratio)
            addDifferential(node,wheels[a].physics.wheelShape,true,wheels[b].physics.wheelShape,true,
                            diff.torqueRatio,ratio)
        end
        removeAllDifferentials(node)
        if awd then
            axle(1,2,f,fr)
            axle(3,4,r,rr)
            addDifferential(node,0,false,1,false,center.torqueRatio,center.maxSpeedRatio)
        else
            axle(3,4,r,rr)
        end
        self:updateMotorProperties()
        d.applied = true
    elseif locksChanged then
        if awd then updateDifferential(node,0,f.torqueRatio,fr) end
        updateDifferential(node,awd and 1 or 0,r.torqueRatio,rr)
    end
    if rebuild or locksChanged then
        d.ratios[FRONT], d.ratios[REAR] = f.torqueRatio, r.torqueRatio
    end
    local reset = mode ~= d.mode or awd ~= d.state[AWD] or front ~= d.state[FRONT]
    if reset or locksChanged then
        d.hill = hill or d.hill
        d.mode = mode
        d.state[AWD], d.state[FRONT], d.state[REAR] = awd,front,rear
        logDrive(self,reason or "Manuell")
        if reset then d.delay = 0 end
        self:raiseDirtyFlags(d.dirty)
        if self.isClient then display(d) end
    end
    return true
end

-- Compare axle midpoints on the actual road surface, including bridges.
-- Averaging each pair removes crossfall. Never treat missing data as flat.
local function axleContact(left,right)
    local l,r = left.physics,right.physics
    if not (l.hasGroundContact and r.hasGroundContact and l.lastContactY and r.lastContactY) then return end
    return (l.lastContactX+r.lastContactX)*.5, (l.lastContactY+r.lastContactY)*.5,
           (l.lastContactZ+r.lastContactZ)*.5
end

local function roadGrade(wheels)
    local x,y,z = axleContact(wheels[1],wheels[2])
    local u,v,w = axleContact(wheels[3],wheels[4])
    if not x or not u then return nil end
    local run = math.sqrt((x-u)^2+(z-w)^2)
    if run < 1 then return nil end
    return 100*(y-v)/run
end

-- Use the longitudinal component only. Ignore wheels in the air, slow
-- solver jitter at rest and wheels turning slower than travel under braking.
local function tractionSlip(w, groundSpeed)
    local p = w.physics
    if not p.hasGroundContact then return 0 end
    local speed = math.abs(getWheelShapeAxleSpeed(w.node,p.wheelShape)) * p.radius
    if speed <= math.max(.25,groundSpeed) then return 0 end
    local slip = getWheelShapeSlip(w.node,p.wheelShape)
    return math.abs(slip)
end

local function automatic(d, dt)
    if not d.running then
        d.delay = 0
        return false, "Motorstopp"
    end
    if d.state[AWD] then
        d.delay = d.load < LOAD_OFF and d.slip < SLIP_OFF and d.delay + dt or 0
        return d.delay < OFF_MS, "Entlastung"
    end
    d.delay = d.load > LOAD_ON and d.delay + dt or 0
    if d.slip > SLIP_ON then return true, "Schlupf" end
    return d.delay >= ON_MS, "Motorlast"
end

-- Full precision for the controller, tenths of a percent for HUD and clients.
local function sample(self,d,dt)
    d.grade = roadGrade(d.wheels)
    d.running = self:getIsMotorStarted()
    d.speed = math.abs(self:getLastSpeed())
    d.load = d.running and self:getMotorLoadPercentage() or 0
    d.slip = d.running and math.max(tractionSlip(d.wheels[3],d.speed/3.6),
                                    tractionSlip(d.wheels[4],d.speed/3.6)) or 0
    d.sampleMs = d.sampleMs + dt
    if d.sampleMs >= SAMPLE_MS or (not d.running and (d.loadValue>0 or d.slipValue>0))
       or (d.slip > SLIP_ON and not d.state[AWD] and d.mode == AUTO) then
        d.sampleMs = 0
        local load = math.floor(math.clamp(d.load,0,1)*1000+.5)
        local slip = math.floor(math.clamp(d.slip,0,1)*1000+.5)
        local grade = d.grade and math.floor(math.clamp(d.grade,-99.9,99.9)*10+.5)
        if load ~= d.loadValue or slip ~= d.slipValue or grade ~= d.gradeValue then
            d.loadValue, d.slipValue, d.gradeValue = load, slip, grade
            self:raiseDirtyFlags(d.dirty)
        end
    end
end

-- Bits 1 and 2 identify locks owned by the hill controller. A manual lock
-- must survive a crest even if the other axle is still automatic.
local function hillControl(self,d,dt)
    local forward = (self.movingDirection or 0) > 0
    local engage = d.mode == AUTO and d.running and forward and d.speed < LIMIT
               and d.grade and d.grade >= GRADE_ON and d.load >= HILL_LOAD
               and not d.state[FRONT] and not d.state[REAR] and not d.inhibit
    d.climb = engage and d.climb+dt or 0
    if d.climb >= CLIMB_MS then
        if apply(self,true,true,true,AUTO,"Berg",3) then d.climb = 0 end
    end
    if d.hill == 0 and not d.inhibit then
        d.crest = 0
        return
    end
    d.crest = d.grade and d.grade < GRADE_OFF and d.crest+dt or 0
    if d.crest >= CREST_MS or not d.running then
        local front = d.state[FRONT] and bit32.band(d.hill,1)==0
        local rear = d.state[REAR] and bit32.band(d.hill,2)==0
        if d.hill == 0 or apply(self,d.state[AWD],front,rear,d.mode,d.running and "Kuppe" or "Motorstopp",0) then
            d.crest, d.inhibit = 0, false
        end
    end
end

-- A speed ratio alone may still allow slip. Also bias torque towards the
-- slower wheel on a locked axle, without changing engine power or tyre grip.
local function balance(self, index, left, right, physicalIndex)
    local d = self.r3dDrive
    local function speed(w)
        return math.abs(getWheelShapeAxleSpeed(w.node,w.physics.wheelShape))
    end
    local a,b = speed(d.wheels[left]),speed(d.wheels[right])
    local delta = (b-a)/math.max(1,a,b)
    local target = .5 + .32*delta
    local ratio = d.ratios[index] + .45*(target-d.ratios[index])
    if math.abs(ratio-d.ratios[index]) > .002 then
        updateDifferential(self.spec_motorized.motorizedNode,physicalIndex,ratio,1)
        d.ratios[index] = ratio
    end
end

-- Absolute multipliers relative to the XML field setup. Ground speed is
-- independent of wheel spin, direction, engine load and differential mode.
local function suspension(d,dt)
    d.suspensionMs = d.suspensionMs + dt
    if d.roadPercent ~= nil and d.suspensionMs < SUSPENSION_MS then return end
    local x = math.clamp((d.speed-FIELD_KMH)/(ROAD_KMH-FIELD_KMH),0,1)
    local target = x*x*(3-2*x)
    if d.roadPercent == nil then
        d.roadBlend = target
    else
        -- Ease through braking and throttle changes, even after a frame hitch.
        local step = math.min(d.suspensionMs,120)/1000
        local delta = (target-d.roadBlend)*(1-math.exp(-step/.22))
        d.roadBlend = d.roadBlend + math.clamp(delta,-step,step)
    end
    d.suspensionMs = 0
    local percent = math.floor(d.roadBlend*100+.5)
    -- The setter schedules a wheel physics refresh. Ignore tiny speed jitter
    -- in the transition, but always reach the exact field and road settings.
    if percent == d.roadPercent or (d.roadPercent ~= nil and percent > 0 and percent < 100
       and math.abs(percent-d.roadPercent) < 2) then return end
    local t = percent/100
    for i=1,4 do
        local spring = i <= 2 and 84/54 or 96/42
        local damping = i <= 2 and 60/38 or 68/40
        d.wheels[i].physics:setSuspensionMultipliers(1+t*(spring-1),1+t*(damping-1))
    end
    d.roadPercent = percent
end

function R3DDrive:onUpdate(dt)
    if not self.isServer or not self.isAddedToPhysics then return end
    local d = self.r3dDrive
    local awd,front,rear = d.state[AWD],d.state[FRONT],d.state[REAR]
    if not d.applied and not apply(self,awd,front,rear) then return end
    sample(self,d,dt)
    suspension(d,dt)
    hillControl(self,d,dt)
    awd,front,rear = d.state[AWD],d.state[FRONT],d.state[REAR]
    if d.mode == AUTO and not front then
        local target,reason = automatic(d,dt)
        if target ~= awd and apply(self,target,front,rear,d.mode,reason) then awd = target end
    end
    if d.running and (d.speed > .5 or d.load > LOAD_ON or d.slip > SLIP_ON) then
        d.logMs = d.logMs + dt
        if not d.loggedLimits or d.logMs >= LOG_MS then logDrive(self,"Messung") end
    end
    if front or rear then
        d.elapsed = d.elapsed+dt
        if d.elapsed >= 80 then
            d.elapsed = 0
            if front then balance(self,FRONT,1,2,0) end
            if rear then balance(self,REAR,3,4,awd and 1 or 0) end
        end
    end
end

local function blocked(self, button)
    local state = self.r3dDrive.state
    if button == AWD and state[FRONT] and bit32.band(self.r3dDrive.hill,1)==0 then
        return "r3dUnlockFront"
    end
    -- Always allow release, even if a heavy trailer pushes downhill.
    if (button == FRONT or button == REAR) and not state[button]
       and math.abs(self:getLastSpeed()) > LIMIT then
        return "r3dSlowDown"
    end
end

local function switch(self, button)
    if blocked(self,button) then return end
    local state = self.r3dDrive.state
    local mode = self.r3dDrive.mode
    local hill = self.r3dDrive.hill
    local awd, front, rear = state[AWD],state[FRONT],state[REAR]
    if button == AWD then
        if bit32.band(hill,1)~=0 then front = false end
        if bit32.band(hill,2)~=0 then rear = false end
        hill = 0
        mode = (mode + 1) % 3
        awd = mode == ON
    elseif button == FRONT then
        hill = bit32.band(hill,2)
        front = not front
        awd = front or (mode ~= OFF and awd)
    elseif button == REAR then
        hill = bit32.band(hill,1)
        rear = not rear
    else
        return
    end
    local override = hill ~= self.r3dDrive.hill
    if apply(self,awd,front,rear,mode,"Manuell",hill) then
        self.r3dDrive.climb = 0
        if override then self.r3dDrive.inhibit = true end
    end
end

-- Clients send only a button press. Speed checks and changes are authoritative.
R3DDriveRequestEvent = {}
local eventMt = Class(R3DDriveRequestEvent, Event)
InitEventClass(R3DDriveRequestEvent, "R3DDriveRequestEvent")

function R3DDriveRequestEvent.emptyNew()
    return Event.new(eventMt)
end

function R3DDriveRequestEvent:writeStream(streamId,connection)
    NetworkUtil.writeNodeObject(streamId,self.vehicle)
    streamWriteUIntN(streamId,self.button,2)
end

function R3DDriveRequestEvent:readStream(streamId,connection)
    self.vehicle = NetworkUtil.readNodeObject(streamId)
    self.button = streamReadUIntN(streamId,2)
    self:run(connection)
end

function R3DDriveRequestEvent:run(connection)
    local v = self.vehicle
    if not connection.isServer and v ~= nil and v.isServer and v.r3dDrive ~= nil
       and v:getOwnerConnection() == connection and v:getIsControlled() then
        switch(v,self.button)
    end
end

function R3DDrive:onRegisterActionEvents(active,ignoreSelection)
    if not self.isClient then return end
    local d = self.r3dDrive
    self:clearActionEventsTable(d.events)
    d.ids = {}
    if not ignoreSelection then return end
    for i,key in ipairs(actions) do
        local _,id = self:addActionEvent(d.events,InputAction[key],self,R3DDrive.onButton,
                                         false,true,false,true,nil)
        d.ids[i] = id
    end
    display(d)
end

function R3DDrive:onButton(actionName)
    if not self:getIsActiveForInput(true) then return end
    for button,key in ipairs(actions) do
        if actionName == InputAction[key] then
            local warning = blocked(self,button)
            if warning then
                g_currentMission:showBlinkingWarning(g_i18n:getText(warning),2000)
            elseif self.isServer then
                switch(self,button)
            else
                local request = R3DDriveRequestEvent.emptyNew()
                request.vehicle,request.button = self,button
                g_client:getServerConnection():sendEvent(request)
            end
            return
        end
    end
end

local function writeState(d,streamId)
    streamWriteUIntN(streamId,d.mode,2)
    for i=1,3 do streamWriteBool(streamId,d.state[i]) end
    streamWriteUIntN(streamId,d.loadValue,10)
    streamWriteUIntN(streamId,d.slipValue,10)
    streamWriteUIntN(streamId,d.hill,2)
    streamWriteUIntN(streamId,d.gradeValue and d.gradeValue+1000 or 0,11)
end

local function readState(d,streamId)
    d.mode = streamReadUIntN(streamId,2)
    for i=1,3 do d.state[i] = streamReadBool(streamId) end
    d.loadValue = streamReadUIntN(streamId,10)
    d.slipValue = streamReadUIntN(streamId,10)
    d.hill = streamReadUIntN(streamId,2)
    local encoded = streamReadUIntN(streamId,11)
    d.gradeValue = encoded ~= 0 and encoded-1000 or nil
    display(d)
end

function R3DDrive:onWriteStream(streamId,connection)
    if not connection.isServer then writeState(self.r3dDrive,streamId) end
end

function R3DDrive:onReadStream(streamId,connection)
    if connection.isServer then readState(self.r3dDrive,streamId) end
end

function R3DDrive:onWriteUpdateStream(streamId,connection,dirtyMask)
    local d = self.r3dDrive
    if not connection.isServer and streamWriteBool(streamId,bit32.band(dirtyMask,d.dirty) ~= 0) then
        writeState(d,streamId)
    end
end

function R3DDrive:onReadUpdateStream(streamId,timestamp,connection)
    if connection.isServer and streamReadBool(streamId) then readState(self.r3dDrive,streamId) end
end
