import React, { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { knowledgeApi } from '../api/knowledge';
import toast from 'react-hot-toast';
import {
  BookOpen, Upload, Trash2, RotateCw, Search, FileText, CheckCircle2,
  Clock, AlertCircle, Sparkles, Send, ShieldCheck
} from 'lucide-react';
import { clsx } from 'clsx';

export default function KnowledgePage() {
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);

  const [queryInput, setQueryInput] = useState('');
  const [qaResult, setQaResult] = useState<any>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['knowledge-docs'],
    queryFn: () => knowledgeApi.listDocuments(),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => knowledgeApi.uploadDocument(file),
    onSuccess: () => {
      toast.success('Document uploaded! Vector embeddings processing in background.');
      qc.invalidateQueries({ queryKey: ['knowledge-docs'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Upload failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => knowledgeApi.deleteDocument(id),
    onSuccess: () => {
      toast.success('Document and vector embeddings deleted');
      qc.invalidateQueries({ queryKey: ['knowledge-docs'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Delete failed'),
  });

  const reindexMutation = useMutation({
    mutationFn: (id: string) => knowledgeApi.reindex(id),
    onSuccess: () => {
      toast.success('Reindexing triggered');
      qc.invalidateQueries({ queryKey: ['knowledge-docs'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Reindexing failed'),
  });

  const queryMutation = useMutation({
    mutationFn: (q: string) => knowledgeApi.query(q),
    onSuccess: (res) => {
      setQaResult(res.data);
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Query failed'),
  });

  const docs = data?.data?.items || [];

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) uploadMutation.mutate(file);
    e.target.value = '';
  };

  const handleTestQuery = (e: React.FormEvent) => {
    e.preventDefault();
    if (!queryInput.trim()) return;
    queryMutation.mutate(queryInput.trim());
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">RAG Knowledge Engine</h1>
          <p className="text-gray-500 text-sm">Upload company documents, pricing sheets & policies for real-time AI retrieval</p>
        </div>
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.txt,.csv"
          className="hidden"
          onChange={handleFileChange}
        />
        <button
          onClick={() => fileRef.current?.click()}
          disabled={uploadMutation.isPending}
          className="btn-primary text-sm flex items-center gap-2"
        >
          <Upload className="w-4 h-4" />
          {uploadMutation.isPending ? 'Uploading...' : 'Upload Document'}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Document List */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
              <h2 className="text-base font-semibold text-gray-900">Indexed Knowledge Documents</h2>
              <span className="text-xs text-gray-400">{docs.length} uploaded</span>
            </div>

            <div className="divide-y divide-gray-100">
              {isLoading ? (
                <div className="py-12 text-center text-gray-400">Loading documents...</div>
              ) : docs.length === 0 ? (
                <div className="py-12 text-center text-gray-400 space-y-2">
                  <FileText className="w-8 h-8 text-gray-300 mx-auto" />
                  <p className="text-sm">No knowledge documents yet.</p>
                  <p className="text-xs text-gray-400">Upload your product PDF, pricing sheet, or company FAQ.</p>
                </div>
              ) : (
                docs.map((doc: any) => (
                  <div key={doc.id} className="p-4 flex items-center justify-between hover:bg-gray-50 transition-colors">
                    <div className="flex items-start gap-3">
                      <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-lg">
                        <FileText className="w-5 h-5" />
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-gray-900">{doc.filename}</p>
                        <div className="flex items-center gap-2 text-xs text-gray-400 mt-0.5">
                          <span>{(doc.file_size / 1024).toFixed(1)} KB</span>
                          <span>•</span>
                          <span>{doc.chunk_count} vector chunks</span>
                          <span>•</span>
                          <span className={clsx(
                            'font-semibold capitalize',
                            doc.status === 'active' ? 'text-emerald-600' :
                            doc.status === 'processing' ? 'text-indigo-600 animate-pulse' : 'text-rose-600'
                          )}>
                            {doc.status}
                          </span>
                        </div>
                        {doc.error_message && (
                          <p className="text-xs text-rose-500 mt-1">{doc.error_message}</p>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => reindexMutation.mutate(doc.id)}
                        disabled={reindexMutation.isPending}
                        className="p-1.5 text-gray-400 hover:text-indigo-600 rounded hover:bg-gray-100"
                        title="Reindex Document"
                      >
                        <RotateCw className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => {
                          if (confirm(`Delete ${doc.filename}?`)) {
                            deleteMutation.mutate(doc.id);
                          }
                        }}
                        disabled={deleteMutation.isPending}
                        className="p-1.5 text-gray-400 hover:text-rose-600 rounded hover:bg-gray-100"
                        title="Delete Document"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Live RAG Query Tester */}
        <div className="space-y-4 lg:col-span-1">
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <h2 className="text-base font-semibold text-gray-900">Interactive RAG Tester</h2>
            </div>
            <p className="text-xs text-gray-500 leading-relaxed">
              Test how the AI assistant retrieves answers from your company documents before conducting real calls.
            </p>

            <form onSubmit={handleTestQuery} className="space-y-3">
              <textarea
                className="input text-xs resize-none"
                rows={3}
                placeholder="Ask a question (e.g. What is the pricing for enterprise packages?)"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
              />
              <button
                type="submit"
                disabled={!queryInput.trim() || queryMutation.isPending}
                className="btn-primary w-full text-xs flex items-center justify-center gap-1.5 disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                {queryMutation.isPending ? 'Searching Vectors...' : 'Test Retrieval'}
              </button>
            </form>

            {qaResult && (
              <div className="pt-3 border-t border-gray-100 space-y-3">
                <div>
                  <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider block mb-1">
                    Retrieved Answer:
                  </span>
                  <div className="bg-indigo-50/60 border border-indigo-100 rounded-lg p-3 text-xs text-gray-800 leading-relaxed">
                    {qaResult.answer}
                  </div>
                </div>

                {qaResult.sources?.length > 0 && (
                  <div>
                    <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider block mb-1">
                      Referenced Chunks ({qaResult.confidence ? `Confidence: ${Math.round(qaResult.confidence * 100)}%` : ''}):
                    </span>
                    <div className="space-y-1.5">
                      {qaResult.sources.map((s: any, idx: number) => (
                        <div key={idx} className="bg-gray-50 p-2 rounded text-[11px] text-gray-600 border border-gray-100">
                          <span className="font-semibold text-gray-800 block mb-0.5">Chunk #{s.chunk_index + 1}</span>
                          <p className="line-clamp-2">{s.content_preview}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
