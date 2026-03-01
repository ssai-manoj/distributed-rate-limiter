-- sliding window: add request to sorted set, reject if over limit

local key = KEYS[1]
local window_size = tonumber(ARGV[1])
local max_requests = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local request_id = ARGV[4]

local window_start = now - window_size
redis.call('ZREMRANGEBYSCORE', key, '-inf', tostring(window_start))

local current_count = redis.call('ZCARD', key)

local allowed = 0
local remaining = math.max(0, max_requests - current_count)

if current_count < max_requests then
    redis.call('ZADD', key, tostring(now), request_id)
    allowed = 1
    remaining = math.max(0, max_requests - current_count - 1)
end

-- when will the oldest entry fall out of the window?
local reset_after = 0
if current_count >= max_requests or remaining == 0 then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    if #oldest >= 2 then
        local oldest_time = tonumber(oldest[2])
        reset_after = math.max(0, (oldest_time + window_size) - now)
    end
end

redis.call('EXPIRE', key, math.ceil(window_size) + 10)

return {allowed, remaining, math.ceil(reset_after * 1000)}
