-- same as token_bucket.lua but read-only (doesn't consume anything)

local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
local tokens = tonumber(bucket[1])
local last_refill = tonumber(bucket[2])

if tokens == nil then
    return {1, max_tokens, 0}
end

local elapsed = math.max(0, now - last_refill)
tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

local remaining = math.floor(tokens)
local allowed = 0
if remaining > 0 then
    allowed = 1
end

local deficit = max_tokens - tokens
local reset_after = 0
if deficit > 0 and refill_rate > 0 then
    reset_after = deficit / refill_rate
end

return {allowed, remaining, math.ceil(reset_after * 1000)}
