import React, { useRef, useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../stores/useStore'

function parseMarkdown(text) {
  return text
    .replace(/## (.+)/g, '<span class="block font-display text-xs text-accent-blue tracking-widest mt-3 mb-1 uppercase">$1</span>')
    .replace(/\*\*(.+?)\*\*/g, '<strong class="text-text-primary">$1</strong>')
    .replace(/🔴/g, '<span class="text-critical">🔴</span>')
    .replace(/🟡/g, '<span class="text-warning">🟡</span>')
    .replace(/🟢/g, '<span class="text-normal">🟢</span>')
    .replace(/\n/g, '<br />')
}

function ChatMessage({ role, text }) {
  return (
    <div className={`mb-3 ${role === 'user' ? 'pl-4' : ''}`}>
      <div className="flex items-center gap-2 mb-1">
        {role === 'user' ? (
          <>
            <span className="text-accent-purple">engineer</span>
            <span className="text-text-muted">:</span>
            <span className="text-accent-purple">~/질문</span>
            <span className="text-text-muted">$</span>
          </>
        ) : (
          <>
            <span className="text-accent-blue">scp@agent</span>
            <span className="text-text-muted">:</span>
            <span className="text-accent-purple">~/응답</span>
            <span className="text-text-muted">$</span>
          </>
        )}
      </div>
      <div
        className="leading-relaxed pl-2 border-l border-accent-blue/20"
        style={{ color: role === 'user' ? '#CBD5E1' : '#94A3B8' }}
        dangerouslySetInnerHTML={{ __html: parseMarkdown(text) }}
      />
    </div>
  )
}

export default function StreamingReport() {
  const { streamingText, isStreaming, analysisResult, askFollowUp, chatHistory, isChatting } = useStore()
  const scrollRef = useRef()
  const inputRef = useRef()
  const [input, setInput] = useState('')

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [streamingText, chatHistory])

  if (!analysisResult && !streamingText) return null

  const urgencyMatch = analysisResult?.llm_report?.match(/긴급도[:\s]*(.+?)(?:\n|$)/i)
  const urgency = urgencyMatch?.[1]?.trim()
  const isHighUrgency = urgency?.includes('높음') || urgency?.includes('HIGH')

  const handleSend = () => {
    if (!input.trim() || isStreaming || isChatting) return
    askFollowUp(input.trim())
    setInput('')
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0 }}
        className="panel-glass rounded-lg overflow-hidden relative corner-bracket"
      >
        {/* 터미널 헤더 */}
        <div className="flex items-center justify-between px-4 py-2 bg-bg/60 border-b border-accent-blue/15">
          <div className="flex items-center gap-3">
            <div className="flex gap-1.5">
              <div className="w-2.5 h-2.5 rounded-full bg-critical/70" />
              <div className="w-2.5 h-2.5 rounded-full bg-warning/70" />
              <div className="w-2.5 h-2.5 rounded-full bg-normal/70" />
            </div>
            <span className="font-mono text-[11px] text-text-muted tracking-widest">
              SCP-AGENT :: AI 분석 리포트 + 대화
            </span>
          </div>

          <div className="flex items-center gap-3">
            {(isStreaming || isChatting) && (
              <motion.div
                animate={{ opacity: [1, 0.4, 1] }}
                transition={{ duration: 0.8, repeat: Infinity }}
                className="flex items-center gap-1.5"
              >
                <div className="w-1.5 h-1.5 rounded-full bg-accent-blue" />
                <span className="font-mono text-[10px] text-accent-blue">생성 중</span>
              </motion.div>
            )}
            {urgency && !isStreaming && !isChatting && (
              <div className={`px-2 py-0.5 rounded border font-mono text-[10px] ${
                isHighUrgency
                  ? 'bg-critical/15 border-critical/40 text-critical'
                  : 'bg-warning/15 border-warning/40 text-warning'
              }`}>
                긴급도: {urgency}
              </div>
            )}
          </div>
        </div>

        {/* 터미널 본문 */}
        <div
          ref={scrollRef}
          className="p-4 font-mono text-xs leading-relaxed overflow-y-auto"
          style={{ background: '#020B18', minHeight: '200px', maxHeight: '380px', color: '#94A3B8' }}
        >
          {/* 최초 분석 결과 */}
          <div className="flex items-center gap-2 mb-3">
            <span className="text-accent-blue">scp@agent</span>
            <span className="text-text-muted">:</span>
            <span className="text-accent-purple">~/분석결과</span>
            <span className="text-text-muted">$</span>
            <span className="text-text-primary ml-1">generate --model qwen2.5:7b --stream</span>
          </div>

          <div className="border-t border-accent-blue/10 pt-3 mb-4">
            {streamingText ? (
              <div
                className="leading-relaxed"
                dangerouslySetInnerHTML={{ __html: parseMarkdown(streamingText) }}
              />
            ) : (
              <span className="text-text-muted italic">분석 결과를 기다리는 중...</span>
            )}
            {isStreaming && (
              <span
                className="inline-block w-2 h-3.5 bg-accent-blue ml-0.5 align-middle"
                style={{ animation: 'blink 1s step-end infinite' }}
              />
            )}
          </div>

          {/* 추가 대화 내역 */}
          {chatHistory && chatHistory.length > 0 && (
            <div className="border-t border-accent-blue/10 pt-3 space-y-3">
              {chatHistory.map((msg, i) => (
                <ChatMessage key={i} role={msg.role} text={msg.text} />
              ))}
              {isChatting && (
                <span
                  className="inline-block w-2 h-3.5 bg-accent-blue ml-0.5 align-middle"
                  style={{ animation: 'blink 1s step-end infinite' }}
                />
              )}
            </div>
          )}

          {/* 프롬프트 커서 */}
          {!isStreaming && !isChatting && streamingText && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="mt-2 flex items-center gap-2"
            >
              <span className="text-accent-blue">scp@agent</span>
              <span className="text-text-muted">:</span>
              <span className="text-accent-purple">~/분석결과</span>
              <span className="text-text-muted">$</span>
              <span
                className="inline-block w-2 h-3.5 bg-accent-blue ml-1 align-middle"
                style={{ animation: 'blink 1s step-end infinite' }}
              />
            </motion.div>
          )}
        </div>

        {/* 채팅 입력창 */}
        {!isStreaming && streamingText && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex items-center gap-2 px-4 py-2.5 bg-bg/80 border-t border-accent-blue/15"
          >
            <span className="font-mono text-[11px] text-accent-purple whitespace-nowrap">engineer@scp $</span>
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="추가 질문을 입력하세요... (예: RF Power 이상의 원인이 뭔가요?)"
              disabled={isChatting}
              className="flex-1 bg-transparent border-none outline-none font-mono text-xs text-text-primary placeholder-text-muted/40 disabled:opacity-50"
              style={{ caretColor: '#00D4FF' }}
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || isChatting}
              className="px-3 py-1 bg-accent-blue/15 border border-accent-blue/40 rounded font-mono text-[10px] text-accent-blue hover:bg-accent-blue/25 disabled:opacity-30 disabled:cursor-not-allowed transition-all whitespace-nowrap"
            >
              {isChatting ? '처리 중...' : '전송 ↵'}
            </button>
          </motion.div>
        )}
      </motion.div>
    </AnimatePresence>
  )
}