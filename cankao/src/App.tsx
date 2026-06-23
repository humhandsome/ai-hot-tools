import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Sparkles, Github, Search, RefreshCw, AlertCircle, Calendar, Star, GitFork, ExternalLink } from 'lucide-react';
import { AITool } from './types';
import { ToolCard } from './components/ToolCard';

export default function App() {
  const [tools, setTools] = useState<AITool[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const fetchTrendingTools = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await fetch('/api/trending-tools');
      
      if (!response.ok) {
        throw new Error('Failed to fetch data');
      }

      const data = await response.json();
      setTools(data);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'An error occurred while fetching trending tools.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTrendingTools();
  }, []);

  const filteredTools = tools.filter(tool => {
    const query = searchQuery.toLowerCase();
    return (
      tool.name.toLowerCase().includes(query) ||
      tool.description?.toLowerCase().includes(query) ||
      tool.topics.some(t => t.toLowerCase().includes(query))
    );
  });

  const featuredTools = filteredTools.length > 0 && !searchQuery ? filteredTools.slice(0, 3) : [];
  const otherTools = filteredTools.slice(featuredTools.length);

  return (
    <div className="min-h-screen bg-[#09090b] text-zinc-100 selection:bg-blue-500/30">
      {/* Header section */}
      <div className="relative pt-20 pb-12 overflow-hidden">
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[400px] opacity-20 pointer-events-none">
          <div className="absolute inset-0 bg-blue-500 blur-[120px] rounded-full mix-blend-screen" />
        </div>
        
        <div className="relative z-10 max-w-7xl mx-auto px-6 text-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/5 border border-white/10 text-sm font-mono text-zinc-400 mb-8"
          >
            <Calendar className="w-4 h-4 text-blue-400" />
            <span>{new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</span>
          </motion.div>
          
          <motion.h1 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="text-5xl md:text-6xl font-display font-bold tracking-tight mb-6"
          >
            Daily AI Recommendations
          </motion.h1>
          
          <motion.p 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="text-lg text-zinc-400 max-w-2xl mx-auto mb-10"
          >
            Discover a handpicked open-source AI tool every day. We scour GitHub so you can focus on building.
          </motion.p>

          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="max-w-md mx-auto relative group"
          >
            <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
              <Search className="h-5 w-5 text-zinc-500 group-focus-within:text-blue-400 transition-colors" />
            </div>
            <input
              type="text"
              className="block w-full pl-11 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl text-zinc-200 placeholder-zinc-500 focus:bg-white/10 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50 outline-none transition-all"
              placeholder="Search tools, topics, or descriptions..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </motion.div>
        </div>
      </div>

      <main className="max-w-7xl mx-auto px-6 pb-24 relative z-10">
        {error && (
          <div className="mb-8 p-4 bg-red-500/10 border border-red-500/20 rounded-xl flex items-start gap-3 text-red-400">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
            <div>
              <h3 className="font-medium text-red-300">Failed to load data</h3>
              <p className="text-sm mt-1">{error}</p>
              <button 
                onClick={fetchTrendingTools}
                className="mt-3 px-4 py-2 bg-red-500/10 hover:bg-red-500/20 text-red-300 rounded-lg text-sm transition-colors flex items-center gap-2"
              >
                <RefreshCw className="w-4 h-4" /> Try Again
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <div className="space-y-8">
            <div className="bg-white/5 border border-white/5 rounded-3xl p-8 h-80 animate-pulse w-full" />
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
              {[...Array(8)].map((_, i) => (
                <div key={i} className="bg-white/5 border border-white/5 rounded-2xl p-6 h-64 animate-pulse" />
              ))}
            </div>
          </div>
        ) : (
          <AnimatePresence mode="popLayout">
            {featuredTools.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="mb-16"
              >
                <div className="flex items-center gap-2 mb-6">
                  <Sparkles className="w-5 h-5 text-blue-400" />
                  <h2 className="text-xl font-display font-bold text-white">Today's Top Picks</h2>
                </div>
                
                <div className="space-y-6">
                  {featuredTools.map((tool) => (
                    <div key={tool.id} className="bg-gradient-to-br from-blue-500/10 to-purple-500/10 border border-white/10 rounded-3xl p-8 md:p-10 relative overflow-hidden group">
                      <div className="absolute top-0 right-0 p-8 opacity-10 group-hover:opacity-20 transition-opacity flex-shrink-0">
                        <Github className="w-48 h-48" />
                      </div>
                      
                      <div className="relative z-10 flex flex-col md:flex-row gap-8 items-start">
                        <img 
                          src={tool.ownerAvatar} 
                          alt={`${tool.fullName} owner`} 
                          className="w-24 h-24 rounded-2xl bg-white/10 shadow-xl border border-white/10 shrink-0"
                        />
                        <div className="flex-grow w-full min-w-0">
                          <div className="flex flex-wrap items-center justify-between gap-4 mb-2">
                            <h3 className="text-3xl font-display font-bold text-white truncate max-w-full" title={tool.name}>
                              {tool.name}
                            </h3>
                            <a 
                              href={tool.url} 
                              target="_blank" 
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors font-medium text-sm border border-white/5 shrink-0"
                            >
                              View Repository <ExternalLink className="w-4 h-4" />
                            </a>
                          </div>
                          
                          <p className="text-blue-300 font-mono mb-6 truncate max-w-full" title={tool.fullName}>{tool.fullName}</p>
                          
                          <p className="text-lg text-zinc-300 mb-8 max-w-3xl leading-relaxed line-clamp-3">
                            {tool.description || 'No description provided.'}
                          </p>
                          
                          <div className="flex flex-wrap items-center gap-6">
                            <div className="flex items-center gap-4 text-sm font-mono text-zinc-400">
                              <span className="flex items-center gap-1.5 text-yellow-500/90 bg-yellow-500/10 px-3 py-1.5 rounded-lg">
                                <Star className="w-4 h-4 text-yellow-500" /> 
                                {tool.stars.toLocaleString()}
                              </span>
                              <span className="flex items-center gap-1.5 bg-white/5 px-3 py-1.5 rounded-lg border border-white/5">
                                <GitFork className="w-4 h-4" /> 
                                {tool.forks.toLocaleString()}
                              </span>
                            </div>
                            
                            <div className="flex gap-2 flex-wrap">
                              {tool.topics.map(topic => (
                                <span key={topic} className="px-3 py-1 bg-white/5 border border-white/10 text-zinc-300 text-sm rounded-full">
                                  {topic}
                                </span>
                              ))}
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}

            {otherTools.length > 0 ? (
              <div>
                <h2 className="text-xl font-display font-bold text-white mb-6">
                  {searchQuery ? 'Search Results' : 'More Trending Tools'}
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                  {otherTools.map((tool, index) => (
                    <ToolCard key={tool.id} tool={tool} index={index} />
                  ))}
                </div>
              </div>
            ) : !error && featuredTools.length === 0 && (
              <motion.div 
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="text-center py-20"
              >
                <Github className="w-12 h-12 text-zinc-700 mx-auto mb-4" />
                <h3 className="text-xl font-medium text-zinc-300 mb-2">No tools found</h3>
                <p className="text-zinc-500 max-w-md mx-auto">
                  We couldn't find any tools matching "{searchQuery}". Try a different search term.
                </p>
              </motion.div>
            )}
          </AnimatePresence>
        )}
      </main>
    </div>
  );
}
