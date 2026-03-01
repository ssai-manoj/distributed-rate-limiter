-- read-only version of sliding_window.lua

local key = KEYS[1]
local window_size = tonumber(ARGV[1])
local max_requests = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local window_start = now - window_size
local current_count = redis.call('ZCOUNT', key, tostring(window_start), '+inf')

local remaining = math.max(0, max_requests - current_count)
local allowed = 0
if remaining > 0 then
    allowed = 1
end

local reset_after = 0
if remaining == 0 then
    local oldest = redis.call('ZRANGEBYSCORE', key, tostring(window_start), '+inf', 'LIMIT', 0, 1, 'WITHSCORES')
    if #oldest >= 2 then
        local oldest_time = tonumber(oldest[2])
        reset_after = math.max(0, (oldest_time + window_size) - now)
    end
end

return {allowed, remaining, math.ceil(reset_after * 1000)}
