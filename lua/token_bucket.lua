-- token bucket: consume a token, refill based on elapsed time

local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local requested = tonumber(ARGV[4])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
local tokens = tonumber(bucket[1])
local last_refill = tonumber(bucket[2])

if tokens == nil then
    tokens = max_tokens
    last_refill = now
end

local elapsed = math.max(0, now - last_refill)
tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

local allowed = 0
local remaining = math.floor(tokens)

if tokens >= requested then
    tokens = tokens - requested
    allowed = 1
    remaining = math.floor(tokens)
end

local deficit = max_tokens - tokens
local reset_after = 0
if deficit > 0 and refill_rate > 0 then
    reset_after = deficit / refill_rate
end

-- ttl = 2x full refill time, plus some buffer
local ttl = math.ceil((max_tokens / refill_rate) * 2) + 10
redis.call('HMSET', key, 'tokens', tostring(tokens), 'last_refill', tostring(now))
redis.call('EXPIRE', key, ttl)

return {allowed, remaining, math.ceil(reset_after * 1000)}
