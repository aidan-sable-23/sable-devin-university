/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.exceptionmapper;

import jakarta.ws.rs.container.ContainerRequestContext;
import jakarta.ws.rs.container.ContainerRequestFilter;
import jakarta.ws.rs.ext.Provider;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;

/**
 * Name-bound to {@link ProblemDetailErrors}, so it only runs for resources that opted in. It marks the request so that
 * {@link ErrorResponses} knows which error format to produce.
 */
@Provider
@ProblemDetailErrors
@Component
@Scope("singleton")
public class ProblemDetailErrorsFilter implements ContainerRequestFilter {

    @Override
    public void filter(final ContainerRequestContext requestContext) {
        // in a servlet container, request properties are the servlet request attributes
        requestContext.setProperty(ErrorResponses.PROBLEM_DETAIL_REQUEST_ATTRIBUTE, Boolean.TRUE);
    }
}
