const express = require('express');
const axios = require('axios');
const cors = require('cors');
const rateLimit = require('express-rate-limit');

const app = express();
const PORT = process.env.PORT || 3001;

// Your Google PSE Configuration
const GOOGLE_PSE_CONFIG = {
  apiKey: process.env.GOOGLE_PSE_API_KEY || 'AIzaSyAEzGqjeTh52Tozg-lr-Na5QVCJ8qpMjDg',
  engineId: process.env.GOOGLE_PSE_ENGINE_ID || '07a2d4e2bf93b41d1',
  baseUrl: 'https://www.googleapis.com/customsearch/v1'
};

// Middleware
app.use(cors());
app.use(express.json());

// Rate limiting
const limiter = rateLimit({
  windowMs: 60 * 1000, // 1 minute
  max: 30, // 30 requests per minute
  message: { error: 'Too many requests, please try again later.' }
});
app.use(limiter);

// Search rate limiting (more restrictive for Google API)
const searchLimiter = rateLimit({
  windowMs: 60 * 1000, // 1 minute
  max: 10, // 10 searches per minute
  message: { error: 'Search rate limit exceeded. Please wait before making more requests.' }
});

// Health check endpoint
app.get('/health', (req, res) => {
  res.json({ 
    status: 'healthy', 
    timestamp: new Date().toISOString(),
    version: '1.0.0',
    config: {
      hasApiKey: !!GOOGLE_PSE_CONFIG.apiKey && GOOGLE_PSE_CONFIG.apiKey.length > 10,
      hasEngineId: !!GOOGLE_PSE_CONFIG.engineId && GOOGLE_PSE_CONFIG.engineId.length > 5,
      apiKeyPrefix: GOOGLE_PSE_CONFIG.apiKey ? GOOGLE_PSE_CONFIG.apiKey.substring(0, 8) + '...' : 'NOT_SET'
    }
  });
});

// MCP Server Info
app.get('/mcp/info', (req, res) => {
  res.json({
    name: 'Deep Research MCP Server',
    version: '1.0.0',
    description: 'MCP server for deep research using Google PSE',
    capabilities: [
      'web_search',
      'deep_research',
      'content_analysis',
      'multi_query_research'
    ],
    endpoints: {
      search: '/api/search',
      research: '/api/research',
      analyze: '/api/analyze'
    }
  });
});

// Test endpoint for research API (GET method for browser testing)
app.get('/api/research', (req, res) => {
  res.json({
    message: 'Research API is working! Use POST method with JSON body for actual research.',
    example_body: {
      topic: 'artificial intelligence trends',
      depth: 'comprehensive',
      maxSources: 30,
      includeAnalysis: true
    },
    method: 'POST',
    content_type: 'application/json'
  });
});

// Single search endpoint
app.post('/api/search', searchLimiter, async (req, res) => {
  try {
    const { query, num = 10, safe = 'active' } = req.body;
    
    if (!query) {
      return res.status(400).json({ error: 'Query parameter is required' });
    }

    const searchParams = {
      key: GOOGLE_PSE_CONFIG.apiKey,
      cx: GOOGLE_PSE_CONFIG.engineId,
      q: query,
      num: Math.min(num, 10), // Max 10 results per request
      safe
    };

    const response = await axios.get(GOOGLE_PSE_CONFIG.baseUrl, {
      params: searchParams,
      timeout: 10000
    });

    const results = {
      query,
      totalResults: response.data.searchInformation?.totalResults || '0',
      searchTime: response.data.searchInformation?.searchTime || '0',
      results: response.data.items ? response.data.items.map(item => ({
        title: item.title,
        link: item.link,
        snippet: item.snippet,
        displayLink: item.displayLink,
        formattedUrl: item.formattedUrl,
        pagemap: item.pagemap
      })) : [],
      timestamp: new Date().toISOString()
    };

    res.json(results);
  } catch (error) {
    console.error('Search error:', {
      message: error.message,
      status: error.response?.status,
      statusText: error.response?.statusText,
      data: error.response?.data,
      url: error.config?.url,
      params: error.config?.params
    });
    res.status(500).json({ 
      error: 'Search failed', 
      details: error.response?.data?.error?.message || error.message,
      statusCode: error.response?.status
    });
  }
});

// Deep research endpoint - multiple searches with analysis
app.post('/api/research', searchLimiter, async (req, res) => {
  try {
    const { 
      topic, 
      depth = 'comprehensive',
      maxSources = 50,
      includeAnalysis = true 
    } = req.body;
    
    if (!topic) {
      return res.status(400).json({ error: 'Topic parameter is required' });
    }

    const researchContext = {
      originalTopic: topic,
      depthLevel: depth,
      maxSources,
      startTime: new Date().toISOString(),
      searches: [],
      allSources: [],
      analysis: {}
    };

    // Generate comprehensive search queries
    const searchQueries = generateResearchQueries(topic, depth);
    
    // Perform searches with delays to respect rate limits
    for (let i = 0; i < searchQueries.length; i++) {
      const query = searchQueries[i];
      
      try {
        // Add delay between searches
        if (i > 0) {
          await delay(2000); // 2 second delay
        }

        const searchParams = {
          key: GOOGLE_PSE_CONFIG.apiKey,
          cx: GOOGLE_PSE_CONFIG.engineId,
          q: query,
          num: 10,
          safe: 'active'
        };

        const response = await axios.get(GOOGLE_PSE_CONFIG.baseUrl, {
          params: searchParams,
          timeout: 10000
        });

        const searchResult = {
          query,
          resultsCount: response.data.items?.length || 0,
          sources: response.data.items ? response.data.items.map(item => ({
            title: item.title,
            link: item.link,
            snippet: item.snippet,
            displayLink: item.displayLink,
            searchQuery: query
          })) : []
        };

        researchContext.searches.push(searchResult);
        researchContext.allSources.push(...searchResult.sources);

        // Stop if we've reached max sources
        if (researchContext.allSources.length >= maxSources) {
          break;
        }

      } catch (searchError) {
        console.error(`Search failed for query "${query}":`, {
          message: searchError.message,
          status: searchError.response?.status,
          statusText: searchError.response?.statusText,
          data: searchError.response?.data,
          config: {
            url: searchError.config?.url,
            params: searchError.config?.params
          }
        });
        researchContext.searches.push({
          query,
          error: searchError.message,
          details: searchError.response?.data,
          sources: []
        });
      }
    }

    // Remove duplicates based on URL
    researchContext.allSources = removeDuplicateSources(researchContext.allSources);

    // Generate analysis if requested
    if (includeAnalysis) {
      researchContext.analysis = generateResearchAnalysis(researchContext);
    }

    researchContext.endTime = new Date().toISOString();
    researchContext.totalDuration = Date.now() - new Date(researchContext.startTime).getTime();

    res.json({
      success: true,
      research: researchContext,
      summary: {
        topic: topic,
        totalSources: researchContext.allSources.length,
        totalSearches: researchContext.searches.length,
        duration: `${Math.round(researchContext.totalDuration / 1000)}s`
      }
    });

  } catch (error) {
    console.error('Research error:', error.message);
    res.status(500).json({ 
      error: 'Research failed', 
      details: error.message 
    });
  }
});

// Content analysis endpoint
app.post('/api/analyze', async (req, res) => {
  try {
    const { sources, analysisType = 'comprehensive' } = req.body;
    
    if (!sources || !Array.isArray(sources)) {
      return res.status(400).json({ error: 'Sources array is required' });
    }

    const analysis = {
      totalSources: sources.length,
      analysisType,
      timestamp: new Date().toISOString(),
      insights: {
        keyTopics: extractKeyTopics(sources),
        sourceTypes: categorizeSourceTypes(sources),
        contentThemes: analyzeContentThemes(sources),
        credibilityAssessment: assessSourceCredibility(sources)
      },
      summary: generateContentSummary(sources),
      recommendations: generateRecommendations(sources)
    };

    res.json(analysis);
  } catch (error) {
    console.error('Analysis error:', error.message);
    res.status(500).json({ 
      error: 'Analysis failed', 
      details: error.message 
    });
  }
});

// Utility Functions

function generateResearchQueries(topic, depth) {
  const baseQueries = [
    topic,
    `${topic} 2024 2025`,
    `${topic} latest news`,
    `${topic} research studies`,
    `${topic} statistics data`
  ];

  const comprehensiveQueries = [
    `${topic} expert analysis`,
    `${topic} case studies`,
    `${topic} trends forecast`,
    `${topic} market analysis`,
    `${topic} best practices`,
    `${topic} challenges problems`,
    `${topic} solutions innovations`,
    `${topic} future outlook`
  ];

  const deepQueries = [
    `${topic} academic research`,
    `${topic} comparative analysis`,
    `${topic} industry reports`,
    `${topic} regulatory changes`,
    `${topic} global perspective`,
    `${topic} emerging technologies`,
    `${topic} competitive landscape`,
    `${topic} investment trends`
  ];

  switch (depth) {
    case 'basic':
      return baseQueries.slice(0, 3);
    case 'comprehensive':
      return [...baseQueries, ...comprehensiveQueries.slice(0, 5)];
    case 'deep':
      return [...baseQueries, ...comprehensiveQueries, ...deepQueries];
    default:
      return baseQueries;
  }
}

function removeDuplicateSources(sources) {
  const seen = new Set();
  return sources.filter(source => {
    if (seen.has(source.link)) {
      return false;
    }
    seen.add(source.link);
    return true;
  });
}

function generateResearchAnalysis(context) {
  return {
    searchEffectiveness: {
      successfulSearches: context.searches.filter(s => !s.error).length,
      totalSearches: context.searches.length,
      averageResultsPerSearch: context.searches
        .filter(s => !s.error)
        .reduce((acc, s) => acc + s.resultsCount, 0) / 
        context.searches.filter(s => !s.error).length || 0
    },
    sourceQuality: assessOverallSourceQuality(context.allSources),
    coverageAnalysis: analyzeCoverage(context.allSources),
    keyFindings: extractKeyFindings(context.allSources)
  };
}

function extractKeyTopics(sources) {
  const topics = {};
  sources.forEach(source => {
    const words = source.title.toLowerCase().split(/\W+/);
    words.forEach(word => {
      if (word.length > 3) {
        topics[word] = (topics[word] || 0) + 1;
      }
    });
  });
  
  return Object.entries(topics)
    .sort(([,a], [,b]) => b - a)
    .slice(0, 10)
    .map(([topic, count]) => ({ topic, mentions: count }));
}

function categorizeSourceTypes(sources) {
  const types = {};
  sources.forEach(source => {
    const domain = source.displayLink || source.link;
    let type = 'other';
    
    if (domain.includes('edu')) type = 'academic';
    else if (domain.includes('gov')) type = 'government';
    else if (domain.includes('org')) type = 'organization';
    else if (['news', 'cnn', 'bbc', 'reuters', 'ap'].some(news => domain.includes(news))) type = 'news';
    else if (['blog', 'medium', 'substack'].some(blog => domain.includes(blog))) type = 'blog';
    
    types[type] = (types[type] || 0) + 1;
  });
  
  return types;
}

function analyzeContentThemes(sources) {
  // Simple theme analysis based on common words in snippets
  const themes = {};
  sources.forEach(source => {
    if (source.snippet) {
      const words = source.snippet.toLowerCase().split(/\W+/);
      words.forEach(word => {
        if (word.length > 4) {
          themes[word] = (themes[word] || 0) + 1;
        }
      });
    }
  });
  
  return Object.entries(themes)
    .sort(([,a], [,b]) => b - a)
    .slice(0, 15)
    .map(([theme, frequency]) => ({ theme, frequency }));
}

function assessSourceCredibility(sources) {
  let credible = 0;
  let questionable = 0;
  
  sources.forEach(source => {
    const domain = source.displayLink || source.link;
    if (domain.includes('edu') || domain.includes('gov') || 
        ['reuters', 'ap', 'bbc', 'nature', 'science'].some(trusted => domain.includes(trusted))) {
      credible++;
    } else if (['blog', 'forum', 'wiki'].some(questionableType => domain.includes(questionableType))) {
      questionable++;
    }
  });
  
  return {
    highCredibility: credible,
    questionable: questionable,
    neutral: sources.length - credible - questionable,
    credibilityScore: Math.round((credible / sources.length) * 100)
  };
}

function assessOverallSourceQuality(sources) {
  const credibility = assessSourceCredibility(sources);
  const diversity = Object.keys(categorizeSourceTypes(sources)).length;
  
  return {
    credibilityScore: credibility.credibilityScore,
    diversityScore: Math.min(diversity * 20, 100), // Max 100
    totalSources: sources.length,
    qualityRating: credibility.credibilityScore > 70 ? 'High' : 
                   credibility.credibilityScore > 40 ? 'Medium' : 'Low'
  };
}

function analyzeCoverage(sources) {
  const sourceTypes = categorizeSourceTypes(sources);
  const hasAcademic = sourceTypes.academic > 0;
  const hasNews = sourceTypes.news > 0;
  const hasGovernment = sourceTypes.government > 0;
  const hasOrganization = sourceTypes.organization > 0;
  
  return {
    comprehensiveness: Math.round(((hasAcademic + hasNews + hasGovernment + hasOrganization) / 4) * 100),
    sourceTypesCovered: Object.keys(sourceTypes).length,
    gaps: {
      needsMoreAcademic: !hasAcademic,
      needsMoreNews: !hasNews,
      needsMoreOfficial: !hasGovernment
    }
  };
}

function extractKeyFindings(sources) {
  // Extract potential key findings from source titles and snippets
  const findings = [];
  sources.slice(0, 10).forEach(source => {
    if (source.snippet) {
      const sentences = source.snippet.split(/[.!?]+/);
      sentences.forEach(sentence => {
        if (sentence.length > 50 && sentence.length < 200) {
          findings.push({
            finding: sentence.trim(),
            source: source.title,
            url: source.link
          });
        }
      });
    }
  });
  
  return findings.slice(0, 5);
}

function generateContentSummary(sources) {
  const keyTopics = extractKeyTopics(sources);
  const themes = analyzeContentThemes(sources);
  
  return {
    mainTopics: keyTopics.slice(0, 5).map(t => t.topic),
    commonThemes: themes.slice(0, 5).map(t => t.theme),
    sourceCount: sources.length,
    coverageAssessment: sources.length > 20 ? 'Comprehensive' : 
                       sources.length > 10 ? 'Good' : 'Limited'
  };
}

function generateRecommendations(sources) {
  const credibility = assessSourceCredibility(sources);
  const coverage = analyzeCoverage(sources);
  
  const recommendations = [];
  
  if (credibility.credibilityScore < 50) {
    recommendations.push('Seek more authoritative sources (.edu, .gov, established media)');
  }
  
  if (coverage.gaps.needsMoreAcademic) {
    recommendations.push('Include academic research and peer-reviewed studies');
  }
  
  if (coverage.gaps.needsMoreOfficial) {
    recommendations.push('Add official government or regulatory sources');
  }
  
  if (sources.length < 10) {
    recommendations.push('Expand research with additional sources for better coverage');
  }
  
  return recommendations;
}

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// Error handling middleware
app.use((error, req, res, next) => {
  console.error('Server error:', error);
  res.status(500).json({ 
    error: 'Internal server error',
    timestamp: new Date().toISOString()
  });
});

// Start server
app.listen(PORT, '0.0.0.0', () => {
  console.log(`🚀 MCP Deep Research Server running on 0.0.0.0:${PORT}`);
  console.log(`📊 Health check: http://10.52.0.3:${PORT}/health`);
  console.log(`🔍 MCP Info: http://10.52.0.3:${PORT}/mcp/info`);
  console.log(`🧠 Research endpoint: http://10.52.0.3:${PORT}/api/research`);
});

module.exports = app;